import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from src.repository import chat_detail_repository
from src.service import chat_user_service


async def get_chat_by_id(
    database: AsyncSession,
    chat_id: uuid.UUID,
    user_id: uuid.UUID,
) -> dict[str, Any] | None:
    """Return a Chat detail record from the repository."""
    user_id = await chat_user_service.validate_requested_user_id(
        database=database,
        user_id=user_id,
    )
    return await chat_detail_repository.get_chat_by_id(
        database=database,
        chat_id=chat_id,
        user_id=user_id,
    )
