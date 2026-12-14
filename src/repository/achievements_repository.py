import logging
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


async def get_achievements(database: AsyncSession) -> list[dict[str, Any]]:
    try:
        result = await database.execute(text("SELECT * FROM achievements"))
        return [dict(row) for row in result.mappings().all()]
    except Exception:
        logger.exception("Failed to query achievements")
        raise
