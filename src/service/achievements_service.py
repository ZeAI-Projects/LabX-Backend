import logging
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from src.repository import achievements_repository

logger = logging.getLogger(__name__)


async def get_achievements(database: AsyncSession) -> list[dict[str, Any]]:
    try:
        return await achievements_repository.get_achievements(database)
    except Exception:
        logger.exception("Failed to fetch achievements")
        raise
