import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from database import transactional_session
from src.repository import chat_delete_repository
from src.service import founder_service


async def delete_chat(
    database: AsyncSession,
    *,
    chat_id: uuid.UUID,
    user_id: uuid.UUID,
) -> uuid.UUID | None:
    """Soft-delete an active Chat owned by the supplied active Founder."""
    async with transactional_session(database, operation="DELETE /api/chats/{chatId}"):
        founder_id = await founder_service.validate_requested_founder_id(
            database=database,
            founder_id=user_id,
        )

        return await chat_delete_repository.soft_delete_owned_active_chat(
            database=database,
            chat_id=chat_id,
            founder_id=founder_id,
        )
