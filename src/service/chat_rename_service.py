import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from database import transactional_session
from src.repository import chat_rename_repository
from src.service import chat_user_service


async def rename_chat(
    database: AsyncSession,
    *,
    chat_id: uuid.UUID,
    user_id: uuid.UUID,
    chat_name: str,
) -> dict[str, Any] | None:
    """Rename an active Chat owned by the supplied active user."""
    async with transactional_session(database, operation="PATCH /api/v1/chats/{chatId}"):
        user_id = await chat_user_service.validate_requested_user_id(
            database=database,
            user_id=user_id,
        )

        return await chat_rename_repository.rename_owned_active_chat(
            database=database,
            chat_id=chat_id,
            user_id=user_id,
            chat_name=chat_name,
        )
