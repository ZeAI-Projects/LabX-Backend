import logging
from uuid import UUID
from typing import Any

from sqlalchemy import String, and_, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.dashboard_models import (
    Domain,
    FounderAssessment,
    Level,
    LevelProgress,
    Mission,
    MissionSubmission,
    ProgressStatus,
    Roadmap,
    RoadmapDetail,
    Stage,
    User,
    UserRole,
)
from src.exceptions import DashboardForbiddenError
from src.models.achievement_model import Achievement, UserAchievement

logger = logging.getLogger(__name__)


async def get_dashboard(
    database: AsyncSession,
    user_id: UUID,
    roadmap_uuid: UUID | None = None,
) -> dict[str, Any] | None:
    """Load the Dashboard data for an active Founder."""
    try:
        user_result = await database.execute(
            select(User).where(User.id == user_id, User.is_active.is_(True))
        )
        user = user_result.scalars().first()
        if user is None:
            return None
        user_role = str(getattr(user.role, "value", user.role)).upper()
        if user_role != UserRole.FOUNDER.value:
            raise DashboardForbiddenError("Dashboard access is restricted to Founders")

        roadmaps_result = await database.execute(
            select(Roadmap)
            .where(Roadmap.user_id == user_id, Roadmap.is_active.is_(True))
            .order_by(Roadmap.created_at.desc())
        )
        roadmaps = list(roadmaps_result.scalars().all())

        if roadmap_uuid is not None:
            selected = next((item for item in roadmaps if item.id == roadmap_uuid), None)
            if selected is None:
                return None
        else:
            selected = roadmaps[0] if roadmaps else None

        # Blocked: the approved ER does not define daily quest status/completion fields.
        daily_quest = None

        rank_result = await database.execute(
            select(
                func.count(func.distinct(User.labx_points)).filter(
                    User.labx_points > user.labx_points
                )
            ).where(User.is_active.is_(True))
        )
        global_rank = int(rank_result.scalar_one()) + 1

        domain_rank = None
        if selected is not None:
            domain_users_result = await database.execute(
                select(User.id, User.labx_points)
                .join(Roadmap, Roadmap.user_id == User.id)
                .where(
                    User.is_active.is_(True),
                    Roadmap.is_active.is_(True),
                    Roadmap.domain_id == selected.domain_id,
                )
            )
            points = [row.labx_points for row in domain_users_result.all()]
            if user.labx_points in points:
                domain_rank = 1 + sum(
                    1 for point in set(points) if point > user.labx_points
                )

        project_progression = None
        if selected is not None:
            domain_result = await database.execute(
                select(Domain.domain_name).where(Domain.id == selected.domain_id)
            )
            domain_name = domain_result.scalar_one_or_none() or ""

            detail_result = await database.execute(
                select(RoadmapDetail, Mission, Level, Stage)
            )
    except Exception:
        logger.exception("Failed to load dashboard for user %s", user_id)
        raise