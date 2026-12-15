from typing import Any
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from src.exceptions import DashboardRepositoryError
from src.repository import repository


async def get_dashboard(
    database: AsyncSession,
    user_id: UUID,
    roadmap_uuid: UUID | None = None,
) -> dict[str, Any] | None:
    """Coordinate Dashboard retrieval for the supplied active Founder."""
    try:
        return await repository.get_dashboard(database, user_id, roadmap_uuid)
    except SQLAlchemyError as exc:
        raise DashboardRepositoryError("Dashboard database operation failed") from exc
