import uuid
from typing import Any

from sqlalchemy import Text, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.orm_models import ChatSession, User


async def get_chats(
    database: AsyncSession,
    search: str | None,
    offset: int,
    limit: int,
    sort_by: str,
    sort_order: str,
    user_id: uuid.UUID,
) -> tuple[list[dict[str, Any]], int]:
    """Fetch active user Chat summaries and their matching total count."""
    filters = [
        User.is_active.is_(True),
        ChatSession.is_active.is_(True),
        ChatSession.user_id == user_id,
    ]
    if search and search.strip():
        search_pattern = f"%{search.strip()}%"
        filters.append(
            ChatSession.chat_name.ilike(search_pattern)
            | ChatSession.chat_description.ilike(search_pattern)
            | ChatSession.context.cast(Text).ilike(search_pattern)
        )

    join_condition = User.id == ChatSession.user_id
    total_count = await database.scalar(
        select(func.count())
        .select_from(ChatSession)
        .join(User, join_condition)
        .where(*filters)
    )

    sort_columns = {
        "chat_name": ChatSession.chat_name,
        "description": ChatSession.chat_description,
        "created_at": ChatSession.created_at,
    }
    sort_column = sort_columns[sort_by]
    sort_direction = sort_order.upper()
    order_expression = {
        "ASC": sort_column.asc(),
        "DESC": sort_column.desc(),
    }[sort_direction]

    result = await database.execute(
        select(
            ChatSession.id.label("chat_uuid"),
            ChatSession.chat_name,
            ChatSession.chat_description.label("description"),
            ChatSession.roadmap_id.label("roadmap_uuid"),
            ChatSession.created_at,
        )
        .join(User, join_condition)
        .where(*filters)
        .order_by(order_expression, ChatSession.id.asc())
        .limit(limit)
        .offset(offset)
    )

    chats = []
    for row in result.mappings().all():
        chat = dict(row)
        if chat["roadmap_uuid"] is not None:
            chat["roadmap_uuid"] = str(chat["roadmap_uuid"])
        chats.append(chat)

    return chats, int(total_count or 0)
