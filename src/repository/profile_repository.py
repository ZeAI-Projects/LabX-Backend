
"""Profile aggregates over the existing ER relationships."""

from uuid import UUID

from sqlalchemy import case, cast, func, select, String
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.profile_model import (
    Achievement,
    UserAchievement,
    ProgressStatus,
)
from src.models.roadmap_model import (
    Level,
    LevelProgress,
    MissionSubmission,
    RoadmapDetail,
    Stage,
)


async def project_progress(
    database: AsyncSession,
    roadmap_ids: list[UUID],
) -> dict[UUID, dict]:
    """Batch progress queries for visible projects, avoiding per-project SQL."""

    if not roadmap_ids:
        return {}

    totals = dict(
        (
            await database.execute(
                select(
                    RoadmapDetail.roadmap_id,
                    func.count(func.distinct(RoadmapDetail.mission_id)),
                )
                .where(
                    RoadmapDetail.roadmap_id.in_(roadmap_ids),
                    RoadmapDetail.is_active.is_(True),
                )
                .group_by(RoadmapDetail.roadmap_id)
            )
        ).all()
    )

    approved = dict(
        (
            await database.execute(
                select(
                    MissionSubmission.roadmap_id,
                    func.count(func.distinct(MissionSubmission.mission_id)),
                )
                .join(
                    RoadmapDetail,
                    (RoadmapDetail.roadmap_id == MissionSubmission.roadmap_id)
                    & (
                        RoadmapDetail.mission_id
                        == MissionSubmission.mission_id
                    ),
                )
                .where(
                    MissionSubmission.roadmap_id.in_(roadmap_ids),
                    cast(
                        MissionSubmission.ai_assessment_status,
                        String,
                    ) == "APPROVED",
                    MissionSubmission.is_active.is_(True),
                    RoadmapDetail.is_active.is_(True),
                )
                .group_by(MissionSubmission.roadmap_id)
            )
        ).all()
    )

    levels = await database.execute(
        select(
            LevelProgress.roadmap_id,
            Stage.stage_name,
            Level.level_order,
        )
        .join(Level, Level.id == LevelProgress.level_id)
        .join(Stage, Stage.id == Level.stage_id)
        .where(
            LevelProgress.roadmap_id.in_(roadmap_ids),
            LevelProgress.is_active.is_(True),
            Level.is_active.is_(True),
            Stage.is_active.is_(True),
            LevelProgress.progress_status.in_(
                [
                    ProgressStatus.IN_PROGRESS,
                    ProgressStatus.COMPLETED,
                ]
            ),
        )
        .order_by(
            case(
                (
                    LevelProgress.progress_status
                    == ProgressStatus.IN_PROGRESS,
                    0,
                ),
                else_=1,
            ),
            Stage.stage_order.desc(),
            Level.level_order.desc(),
        )
    )

    current = {}

    for roadmap_id, stage, level in levels:
        current.setdefault(roadmap_id, (stage, level))

    return {
        roadmap_id: {
            "stage": current.get(roadmap_id, ("", 0))[0],
            "level": current.get(roadmap_id, ("", 0))[1],
            "approved_missions": approved.get(roadmap_id, 0),
            "completed_percentage": round(
                100 * approved.get(roadmap_id, 0) / totals[roadmap_id]
            )
            if totals.get(roadmap_id)
            else 0,
        }
        for roadmap_id in roadmap_ids
    }


async def get_achievements(
    database: AsyncSession,
    user_id: UUID,
) -> list:
    """Fetch badge details and awards in a single join."""

    result = await database.execute(
        select(Achievement, UserAchievement.awarded_at)
        .join(
            UserAchievement,
            UserAchievement.achievement_id == Achievement.id,
        )
        .where(
            UserAchievement.user_id == user_id,
            UserAchievement.is_active.is_(True),
            Achievement.is_active.is_(True),
        )
        .order_by(UserAchievement.awarded_at.desc())
    )

    return [
        (achievement, awarded_at)
        for achievement, awarded_at in result.all()
    ]


async def completed_missions(
    database: AsyncSession,
    user_id: UUID,
) -> int:
    """Count approved mission submissions without loading roadmap structures."""

    return (
        await database.scalar(
            select(func.count(MissionSubmission.id)).where(
                MissionSubmission.user_id == user_id,
                MissionSubmission.is_active.is_(True),
                cast(
                    MissionSubmission.ai_assessment_status,
                    String,
                ) == "APPROVED",
            )
        )
        or 0
    )
