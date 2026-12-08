import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def get_active_founder_ids(database: AsyncSession) -> list[uuid.UUID]:
    result = await database.execute(
        text(
            """
            SELECT id
            FROM public.users
            WHERE role = 'FOUNDER'
              AND is_active IS TRUE
            FOR SHARE
            """
        )
    )
    return list(result.scalars().all())


async def soft_delete_owned_active_chat(
    database: AsyncSession,
    *,
    chat_id: uuid.UUID,
    founder_id: uuid.UUID,
) -> uuid.UUID | None:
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
