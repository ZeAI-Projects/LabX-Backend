
import logging
from typing import Any
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from src.exceptions import (
    DashboardConnectivityError,
    DashboardRepositoryError,
)
from src.repositories import dashboard_repository


logger = logging.getLogger(__name__)


async def get_dashboard(
    database: AsyncSession,
    user_id: UUID,
    roadmap_uuid: UUID | None = None,
) -> dict[str, Any] | None:
    """Retrieve Dashboard data for the configured Founder."""
    try:
        dashboard = await dashboard_repository.get_dashboard(
            database,
            user_id,
            roadmap_uuid,
        )

        return dashboard

    except OSError as exc:
        logger.exception("Database connectivity error in Dashboard service")
        raise DashboardConnectivityError(
            "Database endpoint is unreachable"
        ) from exc

    except SQLAlchemyError as exc:
        logger.exception("Unexpected error in Dashboard service")
        raise DashboardRepositoryError(
            "Dashboard database operation failed"
        ) from exc
