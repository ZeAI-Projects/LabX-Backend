import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from database import transactional_session
from src.repository import chat_delete_repository


class FounderResolutionError(Exception):
    """Raised when there is not exactly one active Founder to use."""


async def delete_chat(
    database: AsyncSession,
    *,
    chat_id: uuid.UUID,
) -> uuid.UUID | None:
    async with transactional_session(database, operation="DELETE /api/chats/{chatId}"):
        founder_ids = await chat_delete_repository.get_active_founder_ids(database)
        if len(founder_ids) != 1:
            raise FounderResolutionError(
                "Chat deletion requires exactly one active Founder."
            )

        return await chat_delete_repository.soft_delete_owned_active_chat(
            database=database,
            chat_id=chat_id,
            founder_id=founder_ids[0],
        )
