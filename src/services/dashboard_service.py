
import logging
from typing import Any
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError, OperationalError, InterfaceError
from sqlalchemy.ext.asyncio import AsyncSession

from src.exceptions import (
    DashboardConnectivityError,
    DashboardForbiddenError,
    DashboardRepositoryError,
)
from src.repositories import dashboard_repository


logger = logging.getLogger(__name__)


async def get_dashboard(
    database: AsyncSession,
    user_id: UUID,
    roadmap_uuid: UUID | None = None,
) -> dict[str, Any] | None:
    """Retrieve and assemble Dashboard data for the configured Founder."""

    try:
        # 1. Fetch Founder and selected roadmap.
        dashboard_context = await dashboard_repository.get_dashboard_context(
            database=database,
            user_id=user_id,
            roadmap_uuid=roadmap_uuid,
        )

        if dashboard_context is None:
            return None

        user = dashboard_context["user"]
        roadmaps = dashboard_context["roadmaps"]
        selected_roadmap = dashboard_context["selected_roadmap"]

        # 2. Fetch KPI data.
        kpi = await dashboard_repository.get_kpi(
            database=database,
            user=user,
            selected_roadmap=selected_roadmap,
        )

        # 3. Fetch roadmap overview.
        roadmap_overview = (
            await dashboard_repository.get_roadmap_overview(
                database=database,
                user_id=user_id,
                roadmaps=roadmaps,
            )
        )

        # 4. Fetch project progression.
        project_progression = (
            await dashboard_repository.get_project_progression(
                database=database,
                user_id=user_id,
                selected_roadmap=selected_roadmap,
            )
        )

        # 5. Fetch achievements.
        achievements = await dashboard_repository.get_achievements(
            database=database,
            user_id=user_id,
        )

        # 6. Fetch events.
        events = await dashboard_repository.get_events(
            database=database,
            user_id=user_id,
        )

        # 7. Assemble Dashboard response.
        dashboard = {
            "kpi": kpi,
            "project_progression": project_progression,
            "roadmap_overview": roadmap_overview,
            "achievements": achievements,
            "events_overview": events,
        }

        return dashboard

    except DashboardForbiddenError:
        raise

    except (OperationalError, InterfaceError, OSError) as exc:
        logger.exception(
            "Database connectivity error in Dashboard service for user %s",
            user_id,
        )
        raise DashboardConnectivityError(
            "Database endpoint is unreachable"
        ) from exc

    except SQLAlchemyError as exc:
        logger.exception(
            "Database error in Dashboard service for user %s",
            user_id,
        )
        raise DashboardRepositoryError(
            "Dashboard database operation failed"
        ) from exc

    except Exception:
        logger.exception(
            "Unexpected error in Dashboard service for user %s",
            user_id,
        )
        raise
