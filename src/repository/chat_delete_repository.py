import uuid

from sqlalchemy import func, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.orm_models import ChatSession


async def soft_delete_owned_active_chat(
    database: AsyncSession,
    *,
    chat_id: uuid.UUID,
    user_id: uuid.UUID,
) -> uuid.UUID | None:
    """Soft-delete an active Chat owned by the supplied user."""
    result = await database.execute(
        update(ChatSession)
        .where(
            ChatSession.id == chat_id,
            ChatSession.user_id == user_id,
            ChatSession.is_active.is_(True),
        )
        .values(
            is_active=False,
            modified_at=func.now(),
            modified_by=user_id,
        )
        .returning(ChatSession.id)
    )
    return result.scalar_one_or_none()
