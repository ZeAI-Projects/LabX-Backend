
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
    database: AsyncSession,
    identity: AuthenticatedUser,
    profile_id: UUID | None = None,
) -> ProfileReadData:
    """
    Retrieve a founder profile.

    An explicitly provided profile UUID returns the public profile view,
    even when the requested UUID belongs to the authenticated user.
    """

    owner = await require_founder(database, identity.id)

    user = (
        await require_founder(database, profile_id)
        if profile_id is not None
        else owner
    )

    return await _render_profile(
        database=database,
        user=user,
        current=profile_id is None,
    )


async def _render_profile(
    database: AsyncSession,
    user: User,
    current: bool,
) -> ProfileReadData:
    """
    Build the profile response.

    Private aggregates, achievements, and projects are included only
    in the authenticated owner's profile view.
    """

    projects = (
        await founder_repository.get_projects(database, user.id)
        if current
        else []
    )

    achievements = (
        await profile_repository.get_achievements(database, user.id)
        if current
        else []
    )

    completed = (
        await profile_repository.completed_missions(database, user.id)
        if current
        else 0
    )

    # Normalize project UUID values before passing them to the repository.
    project_ids = [
        project["project_uuid"]
        if isinstance(project["project_uuid"], UUID)
        else UUID(str(project["project_uuid"]))
        for project in projects[:2]
        if project.get("project_uuid") is not None
    ]

    progress = await profile_repository.project_progress(
        database,
        project_ids,
    )

    return profile_view(
        user,
        current,
        projects,
        achievements,
        completed,
        progress,
    )


async def update_profile(
    database: AsyncSession,
    identity: AuthenticatedUser,
    patch: ProfileUpdateFields,
    avatar: PreparedUpload | None = None,
    *,
    storage: StorageService | None = None,
) -> ProfileReadData:
    """
    Update supported profile fields.

    Database changes are performed inside a transaction.
    Newly uploaded media is rolled back if the update fails.
    """

    storage = storage or StorageService()

    try:
        async with database.begin():

            # Lock the authenticated founder record before updating.
            await founder_repository.lock_owner(
                database,
                identity.id,
            )

            user = await require_founder(
                database,
                identity.id,
            )

            # Update display name only when explicitly provided.
            if "display_name" in patch.model_fields_set:
                user.name = patch.display_name

            # Remove the avatar when explicitly set to None.
            if "avatar" in patch.model_fields_set and patch.avatar is None:
                user.avatar_url = None

            # Upload and assign a new avatar when provided.
            if avatar is not None:
                user.avatar_url = await storage.upload(avatar)

            # Update audit fields.
            user.modified_at = database_now()
            user.modified_by = identity.id

            await founder_repository.flush(database)

            # Build the updated profile response.
            result = await _render_profile(
                database=database,
                user=user,
                current=True,
            )

        return result

    except IntegrityError as exc:
        await storage.rollback_uploads()

        raise ApiError(
            409,
            "Profile changes conflict with an existing record.",
        ) from exc

    except Exception:
        await storage.rollback_uploads()
        raise
