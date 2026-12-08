import uuid
from typing import Any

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


async def rename_owned_active_chat(
    database: AsyncSession,
    *,
    chat_id: uuid.UUID,
    founder_id: uuid.UUID,
    chat_name: str,
) -> dict[str, Any] | None:
    result = await database.execute(
        text(
            """
            UPDATE public.chat_sessions
            SET chat_name = :chat_name
            WHERE id = :chat_id
              AND user_id = :founder_id
              AND is_active IS TRUE
            RETURNING
                id AS chat_uuid,
                chat_name,
                chat_description AS description,
                roadmap_id AS roadmap_uuid,
                created_at
            """
        ),
        {
            "chat_id": chat_id,
            "founder_id": founder_id,
            "chat_name": chat_name,
        },
    )
    row = result.mappings().first()
    if row is None:
        return None

    chat = dict(row)
    chat["chat_uuid"] = str(chat["chat_uuid"])
    if chat["roadmap_uuid"] is not None:
        chat["roadmap_uuid"] = str(chat["roadmap_uuid"])
    return chat
