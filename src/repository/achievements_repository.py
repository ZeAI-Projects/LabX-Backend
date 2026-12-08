from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def get_achievements(database: AsyncSession) -> list[dict[str, Any]]:
    result = await database.execute(text("SELECT * FROM achievements"))
    return [dict(row) for row in result.mappings().all()]
