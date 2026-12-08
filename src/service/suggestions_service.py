from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from src.repository import suggestions_repository


async def get_suggestions(database: AsyncSession) -> list[dict[str, Any]]:
    """Fetch active global chat suggestions."""
    return await suggestions_repository.get_suggestions(database)
