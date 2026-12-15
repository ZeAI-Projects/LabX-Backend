"""Profile reads and ER-backed edits; Passport has its own service."""

from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.base import database_now
from src.models.profile_model import User
from src.models.profile_schemas import ProfileReadData, ProfileUpdateFields
from src.models.upload_model import PreparedUpload
from src.repository import founder_repository, profile_repository
from src.service.auth_service import AuthenticatedUser
from src.service.founder_service import require_founder
from src.service.storage_service import StorageService
from src.utils.api_errors import ApiError
from src.utils.profile_utils import profile_view


async def get_profile(
    database: AsyncSession, identity: AuthenticatedUser, profile_id: UUID | None = None
) -> ProfileReadData:
    """An explicit profile selector returns the public view, even for one's own UUID."""
    owner = await require_founder(database, identity.id)
    user = await require_founder(database, profile_id) if profile_id else owner
    return await _render_profile(database, user, profile_id is None)


async def _render_profile(database: AsyncSession, user: User, current: bool) -> ProfileReadData:
    """Keep private aggregates and projects limited to the owner view."""
    projects = await founder_repository.get_projects(database, user.id) if current else []
    achievements = await profile_repository.get_achievements(database, user.id) if current else []
    completed = await profile_repository.completed_missions(database, user.id) if current else 0
    progress = await profile_repository.project_progress(
        database, [UUID(p["project_uuid"]) for p in projects[:2]]
    )
    return profile_view(user, current, projects, achievements, completed, progress)


async def update_profile(
    database: AsyncSession,
    identity: AuthenticatedUser,
    patch: ProfileUpdateFields,
    avatar: PreparedUpload | None = None,
    *,
    storage: StorageService | None = None,
) -> ProfileReadData:
    """Persist supported edits atomically and compensate newly uploaded media on failure."""
    storage = storage or StorageService()
    try:
        async with database.begin():
            await founder_repository.lock_owner(database, identity.id)
            user = await require_founder(database, identity.id)
            if "display_name" in patch.model_fields_set:
                user.name = patch.display_name
            if "avatar" in patch.model_fields_set and patch.avatar is None:
                user.avatar_url = None
            if avatar:
                user.avatar_url = await storage.upload(avatar)
            user.modified_at = database_now()
            user.modified_by = identity.id
            await founder_repository.flush(database)
            result = await _render_profile(database, user, True)
        return result
    except IntegrityError as exc:
        await storage.rollback_uploads()
        raise ApiError(409, "Profile changes conflict with an existing record.") from exc
    except Exception:
        await storage.rollback_uploads()
        raise
