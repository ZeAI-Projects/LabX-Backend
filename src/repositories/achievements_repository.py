from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.achievement_model import Achievement


async def get_achievements(database: AsyncSession) -> list[dict[str, Any]]:
    """Return all achievement rows with their database column names."""
    result = await database.execute(select(Achievement))
    achievements = result.scalars().all()
    return [
        {
            column.name: getattr(achievement, column.name)
            for column in Achievement.__table__.columns
        }
        for achievement in achievements
    ]
