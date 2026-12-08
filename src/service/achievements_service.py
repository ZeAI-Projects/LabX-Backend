from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from src.repository import achievements_repository


async def get_achievements(database: AsyncSession) -> list[dict[str, Any]]:
    return await achievements_repository.get_achievements(database)
