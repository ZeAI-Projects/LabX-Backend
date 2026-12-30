from typing import Any

from sqlalchemy import Text, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.mock_qa_entry import MockQAEntry


def _entry_to_dict(entry: MockQAEntry) -> dict[str, Any]:
    """Return a structured mock Q&A record for service-layer processing."""
    return {
        "id": entry.id,
        "question": entry.question,
        "answer": entry.answer,
        "keywords": entry.keywords,
        "topics": entry.topics,
        "is_active": entry.is_active,
        "created_at": entry.created_at,
        "updated_at": entry.updated_at,
    }


async def get_active_mock_qa_entries(
    database: AsyncSession,
) -> list[dict[str, Any]]:
    """Return all active mock Q&A records in a stable order."""
    result = await database.execute(
        select(MockQAEntry)
        .where(MockQAEntry.is_active.is_(True))
        .order_by(MockQAEntry.id)
    )
    return [_entry_to_dict(entry) for entry in result.scalars().all()]


async def search_active_mock_qa_entries(
    database: AsyncSession,
    search_text: str,
) -> list[dict[str, Any]]:
    """Search active records by question, keyword, or topic text."""
    normalized_search = search_text.strip()
    if not normalized_search:
        return []

    escaped_search = (
        normalized_search.replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_")
    )
    search_pattern = f"%{escaped_search}%"
    result = await database.execute(
        select(MockQAEntry)
        .where(
            MockQAEntry.is_active.is_(True),
            MockQAEntry.question.ilike(search_pattern, escape="\\")
            | MockQAEntry.keywords.cast(Text).ilike(search_pattern, escape="\\")
            | MockQAEntry.topics.cast(Text).ilike(search_pattern, escape="\\"),
        )
        .order_by(MockQAEntry.id)
    )
    return [_entry_to_dict(entry) for entry in result.scalars().all()]


__all__ = [
    "get_active_mock_qa_entries",
    "search_active_mock_qa_entries",
]
