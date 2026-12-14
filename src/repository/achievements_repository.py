"""Legacy achievements query using explicit ER columns."""

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.profile_model import Achievement


async def get_achievements(database: AsyncSession) -> list[dict[str, Any]]:
    """Preserve the archive route's response fields without a schema-dependent SELECT *."""
    rows = await database.execute(select(Achievement.__table__))
    return [dict(row) for row in rows.mappings()]
