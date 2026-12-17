import uuid
from typing import Any

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.orm_models import ChatSession


async def rename_owned_active_chat(
    database: AsyncSession,
    *,
    chat_id: uuid.UUID,
    user_id: uuid.UUID,
    chat_name: str,
) -> dict[str, Any] | None:
    """Rename an active Chat owned by the supplied user."""
    result = await database.execute(
        update(ChatSession)
        .where(
            ChatSession.id == chat_id,
            ChatSession.user_id == user_id,
            ChatSession.is_active.is_(True),
        )
        .values(chat_name=chat_name)
        .returning(ChatSession)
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
    }
