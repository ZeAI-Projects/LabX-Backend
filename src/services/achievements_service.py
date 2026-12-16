from typing import Any

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from src.exceptions import AchievementsRepositoryError
from src.repositories import achievements_repository


async def get_achievements(database: AsyncSession) -> list[dict[str, Any]]:
    """Retrieve achievement rows and translate database failures."""
    try:
        return await achievements_repository.get_achievements(database)
    except (OSError, SQLAlchemyError) as exc:
        raise AchievementsRepositoryError(
            "Achievements database operation failed"
        ) from exc
