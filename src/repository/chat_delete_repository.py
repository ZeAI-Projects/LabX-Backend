import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def soft_delete_owned_active_chat(
    database: AsyncSession,
    *,
    chat_id: uuid.UUID,
    founder_id: uuid.UUID,
) -> uuid.UUID | None:
    """Soft-delete an active Chat owned by the supplied Founder."""
    result = await database.execute(
        text(
            """
            UPDATE public.chat_sessions
            SET is_active = FALSE
            WHERE id = :chat_id
              AND user_id = :founder_id
              AND is_active IS TRUE
            RETURNING id
            """
        ),
        {
            "chat_id": chat_id,
            "founder_id": founder_id,
        },
    )
    return result.scalar_one_or_none()
