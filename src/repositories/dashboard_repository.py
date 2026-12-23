
import logging
from typing import Any
from uuid import UUID

from sqlalchemy import String, and_, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.exceptions import DashboardForbiddenError
from src.models.achievement_model import Achievement, UserAchievement
from src.models.daily_quest_model import UserQuest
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

logger = logging.getLogger(__name__)


# --------------------------------------------------
# DASHBOARD CONTEXT
# --------------------------------------------------

async def get_dashboard_context(
    database: AsyncSession,
    user_id: UUID,
    roadmap_uuid: UUID | None = None,
) -> dict[str, Any] | None:
    """Validate the active Founder and select the requested roadmap."""

    try:
        user_result = await database.execute(
            select(User).where(
                User.id == user_id,
                User.is_active.is_(True),
            )
        )

        user = user_result.scalars().first()

        if user is None:
            return None

        user_role = str(
            getattr(user.role, "value", user.role)
        ).upper()

        if user_role != UserRole.FOUNDER.value:
            raise DashboardForbiddenError(
                "Dashboard access is restricted to Founders"
            )

        roadmaps_result = await database.execute(
            select(Roadmap)
            .where(
                Roadmap.user_id == user_id,
                Roadmap.is_active.is_(True),
            )
            .order_by(Roadmap.created_at.desc())
        )

        roadmaps = list(
            roadmaps_result.scalars().all()
        )

        if roadmap_uuid is not None:
            selected_roadmap = next(
                (
                    roadmap
                    for roadmap in roadmaps
                    if roadmap.id == roadmap_uuid
                ),
                None,
            )

            if selected_roadmap is None:
                return None
        else:
            selected_roadmap = (
                roadmaps[0] if roadmaps else None
            )

        return {
            "user": user,
            "roadmaps": roadmaps,
            "selected_roadmap": selected_roadmap,
        }

    except DashboardForbiddenError:
        raise

    except Exception:
        logger.exception(
            "Failed to fetch Dashboard context for user %s",
            user_id,
        )
        raise


# --------------------------------------------------
# DASHBOARD KPI
# --------------------------------------------------

async def get_kpi(
    database: AsyncSession,
    user: User,
    selected_roadmap: Roadmap | None,
) -> dict[str, Any]:
    """Fetch Dashboard KPI information."""

    try:
        # Count unique completed Daily Quests.
        daily_quest_result = await database.execute(
            select(
                func.count(
                    func.distinct(UserQuest.quest_uuid)
                )
            ).where(
                UserQuest.user_uuid == user.id,
                UserQuest.is_active.is_(True),
            )
        )

        daily_quest = int(
            daily_quest_result.scalar_one()
        )

        logger.info(
            "Dashboard Daily Quest check | user_id=%s | completed_quests=%s",
            user.id,
            daily_quest,
        )

        # Fetch total LabX coins earned from Daily Quests.
        coins_result = await database.execute(
            select(
                func.coalesce(
                    func.sum(UserQuest.labx_coins),
                    0,
                )
            ).where(
                UserQuest.user_uuid == user.id,
                UserQuest.is_active.is_(True),
            )
        )

        labx_coins = int(
            coins_result.scalar_one()
        )

        logger.info(
            "Dashboard coins check | user_id=%s | labx_coins=%s",
            user.id,
            labx_coins,
        )

        # Global rank.
        rank_result = await database.execute(
            select(
                func.count(
                    func.distinct(User.labx_points)
                ).filter(
                    User.labx_points > user.labx_points
                )
            ).where(
                User.is_active.is_(True)
            )
        )

        global_rank = int(
            rank_result.scalar_one()
        ) + 1

        # Domain rank.
        domain_rank = None

        if selected_roadmap is not None:
            domain_rank_result = await database.execute(
                select(
                    func.count(
                        func.distinct(User.labx_points)
                    ).filter(
                        User.labx_points > user.labx_points
                    )
                )
                .select_from(User)
                .join(
                    Roadmap,
                    Roadmap.user_id == User.id,
                )
                .where(
                    User.is_active.is_(True),
                    Roadmap.is_active.is_(True),
                    Roadmap.domain_id == selected_roadmap.domain_id,
                )
            )

            domain_rank = int(
                domain_rank_result.scalar_one()
            ) + 1

        return {
            "daily_quest": daily_quest,
            "labx_points": user.labx_points,
            "labx_coins": labx_coins,
            "global_rank": global_rank,
            "domain_rank": domain_rank,
        }

    except Exception:
        logger.exception(
            "Failed to fetch Dashboard KPI for user %s",
            user.id,
        )
        raise


# --------------------------------------------------
# PROJECT PROGRESSION
# --------------------------------------------------

async def get_project_progression(
    database: AsyncSession,
    user_id: UUID,
    selected_roadmap: Roadmap | None,
) -> dict[str, Any] | None:
    """Fetch the selected project's mission and level progression."""

    try:
        if selected_roadmap is None:
            return None

        # Fetch domain name.
        domain_result = await database.execute(
            select(Domain.domain_name).where(
                Domain.id == selected_roadmap.domain_id
            )
        )

        domain_name = (
            domain_result.scalar_one_or_none() or ""
        )

        # Fetch roadmap mission details.
        detail_result = await database.execute(
            select(
                RoadmapDetail,
                Mission,
                Level,
                Stage,
            )
            .join(
                Mission,
                Mission.id == RoadmapDetail.mission_id,
            )
            .join(
                Level,
                Level.id == Mission.level_id,
            )
            .join(
                Stage,
                Stage.id == Level.stage_id,
            )
            .where(
                RoadmapDetail.roadmap_id == selected_roadmap.id,
                RoadmapDetail.user_id == user_id,
                RoadmapDetail.is_active.is_(True),
                Mission.is_active.is_(True),
            )
        )

        detail_rows = detail_result.all()

        unique_mission_ids = {
            row.RoadmapDetail.mission_id
            for row in detail_rows
        }

        total_missions = len(unique_mission_ids)

        # Fetch approved submissions once.
        completed_ids: set[UUID] = set()

        if total_missions:
            submission_result = await database.execute(
                select(
                    MissionSubmission.mission_id
                ).where(
                    MissionSubmission.roadmap_id == selected_roadmap.id,
                    MissionSubmission.user_id == user_id,
                    MissionSubmission.is_active.is_(True),
                    cast(
                        MissionSubmission.ai_assessment_status,
                        String,
                    ) == "APPROVED",
                    MissionSubmission.mission_id.in_(
                        unique_mission_ids
                    ),
                )
            )

            completed_ids = set(
                submission_result.scalars().all()
            )

        completed_missions = len(completed_ids)

        progress_percentage = (
            round(
                100.0 * completed_missions / total_missions,
                2,
            )
            if total_missions
            else 0
        )

        # Current level and stage.
        level_progress_result = await database.execute(
            select(
                LevelProgress,
                Level,
                Stage,
            )
            .join(
                Level,
                Level.id == LevelProgress.level_id,
            )
            .join(
                Stage,
                Stage.id == Level.stage_id,
            )
            .where(
                LevelProgress.roadmap_id == selected_roadmap.id,
                LevelProgress.is_active.is_(True),
            )
            .order_by(
                LevelProgress.completed_at.desc().nullsfirst(),
                Level.level_order,
            )
        )

        level_rows = level_progress_result.all()

        # Prefer an in-progress level.
        # Preserve the existing first-row fallback.
        current_row = next(
            (
                row
                for row in level_rows
                if row.LevelProgress.progress_status
                == ProgressStatus.IN_PROGRESS
            ),
            level_rows[0] if level_rows else None,
        )

        level_number = (
            current_row.Level.level_order
            if current_row
            else 0
        )

        current_stage = (
            current_row.Stage.stage_name
            if current_row
            else None
        )

        # Next incomplete mission.
        next_activity = None

        if detail_rows:
            incomplete = [
                row.Mission
                for row in detail_rows
                if row.Mission.id not in completed_ids
            ]

            if incomplete:
                next_activity = sorted(
                    incomplete,
                    key=lambda mission: (
                        mission.mission_order,
                        mission.mission_title,
                    ),
                )[0].mission_title

        return {
            "project_id": selected_roadmap.id,
            "project_name": selected_roadmap.roadmap_name,
            "project_details": {
                "level": level_number,
                "category": domain_name,
                "current_stage": current_stage,
                "next_activity": next_activity,
            },
            "overall_progress": {
                "progress_percentage": progress_percentage,
            },
            "mission_summary": {
                "completed_missions": completed_missions,
                "remaining_missions": max(
                    total_missions - completed_missions,
                    0,
                ),
            },
        }

    except Exception:
        logger.exception(
            "Failed to fetch project progression for user %s",
            user_id,
        )
        raise


# --------------------------------------------------
# ROADMAP OVERVIEW
# --------------------------------------------------

async def get_roadmap_overview(
    database: AsyncSession,
    user_id: UUID,
    roadmaps: list[Roadmap],
) -> dict[str, Any]:
    """Aggregate roadmap coverage for all active user roadmaps."""

    try:
        roadmap_ids = [
            roadmap.id
            for roadmap in roadmaps
        ]

        # Assessments in progress.
        assessment_result = await database.execute(
            select(
                func.count(FounderAssessment.id)
            ).where(
                FounderAssessment.user_id == user_id,
                cast(
                    FounderAssessment.assessment_status,
                    String,
                ) == "DRAFT",
                FounderAssessment.is_active.is_(True),
            )
        )

        assessments_in_progress = int(
            assessment_result.scalar_one()
        )

        if not roadmap_ids:
            return {
                "roadmaps_ready": None,
                "total_roadmaps": 0,
                "assessments_in_progress": assessments_in_progress,
                "covered_levels": 0,
                "total_levels": 0,
                "covered_stages": 0,
                "total_stages": 0,
                "stages": [],
            }

        # Fetch active roadmap levels and their progress.
        level_result = await database.execute(
            select(
                Level,
                Stage,
                LevelProgress,
            )
            .join(
                Stage,
                Stage.id == Level.stage_id,
            )
            .join(
                Mission,
                Mission.level_id == Level.id,
            )
            .join(
                RoadmapDetail,
                RoadmapDetail.mission_id == Mission.id,
            )
            .outerjoin(
                LevelProgress,
                and_(
                    LevelProgress.level_id == Level.id,
                    LevelProgress.roadmap_id
                    == RoadmapDetail.roadmap_id,
                    LevelProgress.is_active.is_(True),
                ),
            )
            .where(
                Level.is_active.is_(True),
                Stage.is_active.is_(True),
                Mission.is_active.is_(True),
                RoadmapDetail.roadmap_id.in_(roadmap_ids),
                RoadmapDetail.user_id == user_id,
                RoadmapDetail.is_active.is_(True),
            )
            .distinct()
        )

        level_rows = level_result.all()

        # Count unique active levels across the user's roadmaps.
        total_level_result = await database.execute(
            select(
                func.count(
                    func.distinct(Level.id)
                )
            )
            .select_from(RoadmapDetail)
            .join(
                Mission,
                Mission.id == RoadmapDetail.mission_id,
            )
            .join(
                Level,
                Level.id == Mission.level_id,
            )
            .join(
                Stage,
                Stage.id == Level.stage_id,
            )
            .where(
                RoadmapDetail.roadmap_id.in_(roadmap_ids),
                RoadmapDetail.user_id == user_id,
                RoadmapDetail.is_active.is_(True),
                Mission.is_active.is_(True),
                Level.is_active.is_(True),
                Stage.is_active.is_(True),
            )
        )

        total_levels = int(
            total_level_result.scalar_one()
        )

        # A level is counted as covered if it is completed
        # in at least one of the user's active roadmaps.
        completed_level_ids = {
            row.Level.id
            for row in level_rows
            if (
                row.LevelProgress is not None
                and row.LevelProgress.progress_status
                == ProgressStatus.COMPLETED
            )
        }

        covered_levels = len(completed_level_ids)

        # Group levels by stage.
        stage_rows: dict[UUID, dict[str, Any]] = {}

        for row in level_rows:
            stage = row.Stage

            entry = stage_rows.setdefault(
                stage.id,
                {
                    "stage_uuid": stage.id,
                    "stage_name": stage.stage_name,
                    "stage_order": stage.stage_order,
                    "level_ids": set(),
                    "completed_ids": set(),
                },
            )

            entry["level_ids"].add(row.Level.id)

            if row.Level.id in completed_level_ids:
                entry["completed_ids"].add(row.Level.id)

        stages = []

        for entry in sorted(
            stage_rows.values(),
            key=lambda item: item["stage_order"],
        ):
            total = len(entry["level_ids"])
            completed = len(entry["completed_ids"])

            if completed == total and total:
                stage_status = "Covered"
            elif completed:
                stage_status = "Current"
            else:
                stage_status = "Locked"

            stages.append(
                {
                    "stage_uuid": entry["stage_uuid"],
                    "stage_name": entry["stage_name"],
                    "status": stage_status,
                    "levels_completed": completed,
                    "total_levels": total,
                    "progress_percentage": (
                        round(
                            100.0 * completed / total,
                            2,
                        )
                        if total
                        else 0
                    ),
                }
            )

        covered_stages = sum(
            1
            for stage in stages
            if stage["status"] == "Covered"
        )

        return {
            "roadmaps_ready": None,
            "total_roadmaps": len(roadmaps),
            "assessments_in_progress": assessments_in_progress,
            "covered_levels": covered_levels,
            "total_levels": total_levels,
            "covered_stages": covered_stages,
            "total_stages": len(stages),
            "stages": stages,
        }

    except Exception:
        logger.exception(
            "Failed to fetch roadmap overview for user %s",
            user_id,
        )
        raise


# --------------------------------------------------
# ACHIEVEMENTS
# --------------------------------------------------

async def get_achievements(
    database: AsyncSession,
    user_id: UUID,
) -> dict[str, Any]:
    """Aggregate earned and available achievements for the Dashboard."""

    try:
        # Fetch active achievements.
        achievement_result = await database.execute(
            select(Achievement)
            .where(
                Achievement.is_active.is_(True)
            )
            .order_by(
                Achievement.created_at.desc()
            )
        )

        achievements = list(
            achievement_result.scalars().all()
        )

        # Fetch earned achievement IDs in one query.
        earned_result = await database.execute(
            select(
                UserAchievement.achievement_id
            )
            .join(
                Achievement,
                Achievement.id == UserAchievement.achievement_id,
            )
            .where(
                UserAchievement.user_id == user_id,
                UserAchievement.is_active.is_(True),
                Achievement.is_active.is_(True),
            )
            .distinct()
        )

        earned_ids = set(
            earned_result.scalars().all()
        )

        total = len(achievements)
        earned = len(earned_ids)

        items = []

        for achievement in achievements:
            is_earned = achievement.id in earned_ids

            items.append(
                {
                    "achievement_uuid": achievement.id,
                    "name": achievement.achievement_name,
                    "description": achievement.description,
                    "status": (
                        "EARNED"
                        if is_earned
                        else "NOT STARTED"
                    ),
                    "progress_percentage": (
                        100 if is_earned else 0
                    ),
                    "progress_label": (
                        "100% / 100%"
                        if is_earned
                        else "0% / 100%"
                    ),
                }
            )

        return {
            "badges_earned": earned,
            "badges_remaining": max(
                total - earned,
                0,
            ),
            "progress_percentage": (
                round(
                    100.0 * earned / total,
                    2,
                )
                if total
                else 0
            ),
            "items": items,
        }

    except Exception:
        logger.exception(
            "Failed to fetch achievements for user %s",
            user_id,
        )
        raise


# --------------------------------------------------
# EVENTS
# --------------------------------------------------

async def get_events(
    database: AsyncSession,
    user_id: UUID,
) -> dict[str, Any]:
    """Return the existing empty event overview."""

    # Event lifecycle and registration rules are not yet confirmed.
    # Do not introduce unapproved event filters or assumptions.

    return {
        "events_list": {
            "for_you": [],
            "my_events": [],
        }
    }
