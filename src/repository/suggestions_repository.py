from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.orm_models import ChatSuggestion


async def get_suggestions(database: AsyncSession) -> list[dict[str, Any]]:
    """Return up to four randomly selected active global suggestions."""
    query = (
        select(
            ChatSuggestion.id.label("suggestion_uuid"),
            ChatSuggestion.chat_name,
        )
        .where(ChatSuggestion.is_active.is_(True))
        .order_by(func.random())
        .limit(4)
    )
    result = await database.execute(query)
    return [dict(row) for row in result.mappings().all()]
