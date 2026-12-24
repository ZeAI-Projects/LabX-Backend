"""Shared founder access policy for Profile and Passport."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from src.models.profile_model import User
from src.repository import founder_repository
from src.utils.api_errors import ApiError


async def require_founder(database: AsyncSession, user_id: UUID) -> User:
    """Require an existing active founder; account creation belongs to authentication."""
    user = await founder_repository.get_user(database, user_id)
    if user is None:
        raise ApiError(404, "Founder account not found. Complete account registration first.")
    if not user.is_active or user.role != "FOUNDER":
        raise ApiError(403, "An active founder account is required.")
    return user
