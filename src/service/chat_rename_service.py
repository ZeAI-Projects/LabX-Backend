import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from database import transactional_session
from src.exceptions import FounderResolutionError
from src.repository import chat_rename_repository, founder_repository


async def rename_chat(
    database: AsyncSession,
    *,
    chat_id: uuid.UUID,
    chat_name: str,
) -> dict[str, Any] | None:
    """Rename an active Chat owned by the single active Founder."""
    async with transactional_session(database, operation="PATCH /api/chats/{chatId}"):
        founder_ids = await founder_repository.get_active_founder_ids(database)
        if len(founder_ids) != 1:
            raise FounderResolutionError(
                "Chat renaming requires exactly one active Founder."
            )

        return await chat_rename_repository.rename_owned_active_chat(
            database=database,
            chat_id=chat_id,
            founder_id=founder_ids[0],
            chat_name=chat_name,
        )
