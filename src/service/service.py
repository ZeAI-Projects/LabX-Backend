from typing import Any

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from src.exceptions import DashboardRepositoryError
from src.repository import repository


async def get_dashboard(database: AsyncSession, user_id: str | None) -> dict[str, Any]:
    """Coordinate Dashboard retrieval for the supplied active Founder."""
    if user_id is None:
        return {}
    try:
        return await repository.get_dashboard(database, user_id)
    except SQLAlchemyError as exc:
        raise DashboardRepositoryError("Dashboard database operation failed") from exc
