"""Profile reads and ER-backed edits; Passport has its own service."""

from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.base import database_now
from src.models.profile_model import User
from src.models.profile_schemas import ProfileReadData, ProfileUpdateFields
from src.repository.profile_repository import ProfileRepository
from src.service.auth_service import AuthenticatedUser
from src.service.founder_service import require_founder
from src.service.profile_views import profile_view
from src.service.storage_service import PreparedUpload, StorageService
from src.utils.api_errors import ApiError


class ProfileService:
    def __init__(self, session: AsyncSession, storage: StorageService | None = None):
        self.session = session
        self.repository = ProfileRepository(session)
        self.storage = storage or StorageService()

    async def read(self, identity: AuthenticatedUser, profile_id: UUID | None = None) -> ProfileReadData:
        """An explicit profile selector returns the public view, even for one's own UUID."""
        owner = await require_founder(self.repository, identity.id)
        user = await require_founder(self.repository, profile_id) if profile_id else owner
        return await self.render(user, profile_id is None)

    async def render(self, user: User, current: bool) -> ProfileReadData:
        """Keep private aggregates and projects limited to the owner view."""
        projects = await self.repository.get_projects(user.id) if current else []
        achievements = await self.repository.get_achievements(user.id) if current else []
        completed = await self.repository.completed_missions(user.id) if current else 0
        progress = await self.repository.project_progress([UUID(p["project_uuid"]) for p in projects[:2]])
        return profile_view(user, current, projects, achievements, completed, progress)

    async def update(
        self,
        identity: AuthenticatedUser,
        patch: ProfileUpdateFields,
        avatar: PreparedUpload | None = None,
    ) -> ProfileReadData:
        """Persist supported edits atomically and compensate newly uploaded media on failure."""
        try:
            async with self.session.begin():
                await self.repository.lock_owner(identity.id)
                user = await require_founder(self.repository, identity.id)
                if "display_name" in patch.model_fields_set:
                    user.name = patch.display_name
                if "avatar" in patch.model_fields_set and patch.avatar is None:
                    user.avatar_url = None
                if avatar:
                    user.avatar_url = await self.storage.upload(avatar)
                user.modified_at = database_now()
                user.modified_by = identity.id
                await self.repository.flush()
                result = await self.render(user, True)
            return result
        except IntegrityError as exc:
            await self.storage.rollback_uploads()
            raise ApiError(409, "Profile changes conflict with an existing record.") from exc
        except Exception:
            await self.storage.rollback_uploads()
            raise
