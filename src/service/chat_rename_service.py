import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from database import transactional_session
from src.repository import chat_rename_repository
from src.service import founder_service


async def rename_chat(
    database: AsyncSession,
    *,
    chat_id: uuid.UUID,
    user_id: uuid.UUID,
    chat_name: str,
) -> dict[str, Any] | None:
    """Rename an active Chat owned by the supplied active Founder."""
    async with transactional_session(database, operation="PATCH /api/chats/{chatId}"):
        founder_id = await founder_service.validate_requested_founder_id(
            database=database,
            founder_id=user_id,
        )

        return await chat_rename_repository.rename_owned_active_chat(
            database=database,
            chat_id=chat_id,
            founder_id=founder_id,
            chat_name=chat_name,
        )
