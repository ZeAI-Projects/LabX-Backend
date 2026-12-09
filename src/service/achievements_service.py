import logging
from typing import Any
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from src.repository import achievements_repository


logger = logging.getLogger(__name__)


async def get_achievements(
    database: AsyncSession,
    achievement_status: str | None = None,
    search: str | None = None,
    category: str | None = None,
    sort: str | None = None,
    page: int = 1,
    limit: int = 10,
    user_id: uuid.UUID | None = None,
) -> dict[str, Any]:
    """Get filtered, sorted, and paginated achievements with KPI totals."""
    try:
        repository_params = {
            "achievement_status": achievement_status,
            "search": search,
            "category": category,
            "sort": sort,
            "page": page,
            "limit": limit,
        }
        if user_id is not None:
            repository_params["user_id"] = user_id
        return await achievements_repository.get_achievements(
            database,
            **repository_params,
        )
    except Exception as exc:
        logger.exception("Unexpected error in achievement list service")
        raise RuntimeError("Service error while fetching achievements") from exc


async def get_achievement_by_uuid(
    database: AsyncSession,
    achievement_uuid: uuid.UUID,
    user_id: uuid.UUID,
) -> dict[str, Any] | None:
    """Get one achievement by its UUID."""
    try:
        if user_id is None:
            return await achievements_repository.get_achievement_by_uuid(
                database,
                achievement_uuid,
            )
        return await achievements_repository.get_achievement_by_uuid(
            database,
            achievement_uuid,
            user_id=user_id,
        )
    except Exception as exc:
        logger.exception("Unexpected error in achievement detail service")
        raise RuntimeError("Service error while fetching achievement") from exc
