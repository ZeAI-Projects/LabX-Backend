from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from src.repository import suggestions_repository


async def get_suggestions(database: AsyncSession) -> list[dict[str, Any]]:
    """Return active global Chat suggestions from the repository."""
    return await suggestions_repository.get_suggestions(database)
