import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from src.exceptions import InvalidUserSelectionError
from src.repository import chat_user_repository


async def validate_requested_user_id(
    database: AsyncSession,
    user_id: uuid.UUID,
) -> uuid.UUID:
    """Validate the Chat user as an active account."""
    active_user_id = await chat_user_repository.get_active_user_id(
        database=database,
        user_id=user_id,
    )
    if active_user_id is None:
        raise InvalidUserSelectionError()
    return active_user_id
