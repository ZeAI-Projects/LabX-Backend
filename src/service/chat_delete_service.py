import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from database import transactional_session
from src.repository import chat_delete_repository
from src.service import chat_user_service


async def delete_chat(
    database: AsyncSession,
    *,
    chat_id: uuid.UUID,
    user_id: uuid.UUID,
) -> uuid.UUID | None:
    """Soft-delete an active Chat owned by the supplied active user."""
    async with transactional_session(database, operation="DELETE /api/v1/chats/{chatId}"):
        user_id = await chat_user_service.validate_requested_user_id(
            database=database,
            user_id=user_id,
        )

        return await chat_delete_repository.soft_delete_owned_active_chat(
            database=database,
            chat_id=chat_id,
            user_id=user_id,
        )
