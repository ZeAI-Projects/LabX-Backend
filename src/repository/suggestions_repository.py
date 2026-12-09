from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def get_suggestions(database: AsyncSession) -> list[dict[str, Any]]:
    """Return up to four randomly selected active global suggestions."""
    query = text(
        """
        SELECT id AS suggestion_uuid, chat_name
        FROM public.chat_suggestions
        WHERE is_active IS TRUE
        ORDER BY RANDOM()
        LIMIT 4
        """
    )
    result = await database.execute(query)
    return [dict(row) for row in result.mappings().all()]
