import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def soft_delete_owned_active_chat(
    database: AsyncSession,
    *,
    chat_id: uuid.UUID,
    user_id: uuid.UUID,
) -> uuid.UUID | None:
    """Soft-delete an active Chat owned by the supplied user."""
    result = await database.execute(
        text(
            """
            UPDATE public.chat_sessions
            SET is_active = FALSE,
                modified_at = NOW(),
                modified_by = :user_id
            WHERE id = :chat_id
              AND user_id = :user_id
              AND is_active IS TRUE
            RETURNING id
            """
        ),
        {
            "chat_id": chat_id,
            "user_id": user_id,
        },
    )
    return result.scalar_one_or_none()
