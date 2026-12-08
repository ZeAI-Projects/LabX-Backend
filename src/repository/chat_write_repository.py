import json
import uuid
from datetime import datetime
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


async def get_owned_active_chat(
    database: AsyncSession,
    chat_id: uuid.UUID,
    founder_id: uuid.UUID,
) -> dict[str, Any] | None:
    result = await database.execute(
        text(
            """
            SELECT
                cs.id AS chat_uuid,
                cs.chat_name,
                cs.chat_description AS description,
                cs.roadmap_id AS roadmap_uuid,
                cs.created_at,
                cs.context
            FROM public.chat_sessions AS cs
            WHERE cs.id = :chat_id
              AND cs.user_id = :founder_id
              AND cs.is_active IS TRUE
            FOR UPDATE
            """
        ),
        {"chat_id": chat_id, "founder_id": founder_id},
    )
    row = result.mappings().first()
    return dict(row) if row is not None else None


async def insert_chat(
    database: AsyncSession,
    *,
    chat_id: uuid.UUID,
    founder_id: uuid.UUID,
    chat_name: str,
    description: str | None,
    roadmap_uuid: str | None,
    context: list[dict[str, Any]],
    last_message_at: datetime,
) -> dict[str, Any]:
    result = await database.execute(
        text(
            """
            INSERT INTO public.chat_sessions (
                id,
                user_id,
                chat_name,
                chat_description,
                context,
                roadmap_id,
                last_message_at,
                is_active,
                created_at,
                created_by,
                modified_at,
                modified_by
            )
            VALUES (
                :chat_id,
                :founder_id,
                :chat_name,
                :description,
                CAST(:context AS jsonb),
                :roadmap_uuid,
                :last_message_at,
                TRUE,
                NOW(),
                :founder_id,
                NOW(),
                :founder_id
            )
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
            "description": description,
            "roadmap_uuid": roadmap_uuid,
            "context": json.dumps(context),
            "last_message_at": last_message_at,
        },
    )
    row = result.mappings().one()
    chat = dict(row)
    chat["chat_uuid"] = str(chat["chat_uuid"])
    if chat["roadmap_uuid"] is not None:
        chat["roadmap_uuid"] = str(chat["roadmap_uuid"])
    return chat


async def update_chat(
    database: AsyncSession,
    *,
    chat_id: uuid.UUID,
    founder_id: uuid.UUID,
    chat_name: str,
    context: list[dict[str, Any]],
    last_message_at: datetime,
) -> dict[str, Any]:
    result = await database.execute(
        text(
            """
            UPDATE public.chat_sessions
            SET chat_name = :chat_name,
                context = CAST(:context AS jsonb),
                last_message_at = :last_message_at,
                modified_at = NOW(),
                modified_by = :founder_id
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
            "context": json.dumps(context),
            "last_message_at": last_message_at,
        },
    )
    row = result.mappings().one()
    chat = dict(row)
    chat["chat_uuid"] = str(chat["chat_uuid"])
    if chat["roadmap_uuid"] is not None:
        chat["roadmap_uuid"] = str(chat["roadmap_uuid"])
    return chat
