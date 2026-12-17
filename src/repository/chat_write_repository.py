import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import func, insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.orm_models import ChatSession


def _chat_summary(chat_session: ChatSession) -> dict[str, Any]:
    return {
        "chat_uuid": str(chat_session.id),
        "chat_name": chat_session.chat_name,
        "description": chat_session.chat_description,
        "roadmap_uuid": (
            str(chat_session.roadmap_id) if chat_session.roadmap_id is not None else None
        ),
        "created_at": chat_session.created_at,
    }


async def get_owned_active_chat(
    database: AsyncSession,
    chat_id: uuid.UUID,
    user_id: uuid.UUID,
) -> dict[str, Any] | None:
    """Return an active Chat owned by the supplied user for update."""
    result = await database.execute(
        select(ChatSession)
        .where(
            ChatSession.id == chat_id,
            ChatSession.user_id == user_id,
            ChatSession.is_active.is_(True),
        )
        .with_for_update()
    )
    chat_session = result.scalar_one_or_none()
    if chat_session is None:
        return None

    return {
        "chat_uuid": str(chat_session.id),
        "chat_name": chat_session.chat_name,
        "description": chat_session.chat_description,
        "roadmap_uuid": (
            str(chat_session.roadmap_id) if chat_session.roadmap_id is not None else None
        ),
        "created_at": chat_session.created_at,
        "context": chat_session.context,
    }


async def insert_chat(
    database: AsyncSession,
    *,
    chat_id: uuid.UUID,
    user_id: uuid.UUID,
    chat_name: str,
    description: str | None,
    roadmap_uuid: uuid.UUID | None,
    context: list[dict[str, Any]],
    last_message_at: datetime,
) -> dict[str, Any]:
    """Insert a Chat and return its public summary."""
    result = await database.execute(
        insert(ChatSession)
        .values(
            id=chat_id,
            user_id=user_id,
            chat_name=chat_name,
            chat_description=description,
            context=context,
            roadmap_id=roadmap_uuid,
            last_message_at=last_message_at,
            is_active=True,
            created_at=func.now(),
            created_by=user_id,
            modified_at=func.now(),
            modified_by=user_id,
        )
        .returning(ChatSession)
    )
    return _chat_summary(result.scalar_one())


async def update_chat(
    database: AsyncSession,
    *,
    chat_id: uuid.UUID,
    user_id: uuid.UUID,
    chat_name: str,
    context: list[dict[str, Any]],
    last_message_at: datetime,
    roadmap_uuid: uuid.UUID | None = None,
    update_roadmap: bool = False,
) -> dict[str, Any]:
    """Replace a Chat's name and conversation, returning its public summary."""
    values: dict[str, Any] = {
        "chat_name": chat_name,
        "context": context,
        "last_message_at": last_message_at,
        "modified_at": func.now(),
        "modified_by": user_id,
    }
    if update_roadmap:
        values["roadmap_id"] = roadmap_uuid

    result = await database.execute(
        update(ChatSession)
        .where(
            ChatSession.id == chat_id,
            ChatSession.user_id == user_id,
            ChatSession.is_active.is_(True),
        )
        .values(**values)
        .returning(ChatSession)
    )
    return _chat_summary(result.scalar_one())
