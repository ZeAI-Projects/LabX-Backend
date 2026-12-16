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


async def get_dashboard(
    database: AsyncSession,
    user_id: UUID,
    roadmap_uuid: UUID | None = None,
) -> dict[str, Any] | None:
    """Load the Dashboard data for an active Founder."""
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
            .join(Mission, Mission.id == RoadmapDetail.mission_id)
            .join(Level, Level.id == Mission.level_id)
            .join(Stage, Stage.id == Level.stage_id)
            .where(
                RoadmapDetail.roadmap_id == selected.id,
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

        completed_missions = 0
        if total_missions:
            submission_result = await database.execute(
                select(MissionSubmission.mission_id).where(
                    MissionSubmission.roadmap_id == selected.id,
                    MissionSubmission.user_id == user_id,
                    MissionSubmission.is_active.is_(True),
                    cast(MissionSubmission.ai_assessment_status, String) == "APPROVED",
                    MissionSubmission.mission_id.in_(unique_mission_ids),
                )
            )
            completed_missions = len(set(submission_result.scalars().all()))

        progress_percentage = (
            round(100.0 * completed_missions / total_missions, 2)
            if total_missions
            else 0
        )

        level_progress_result = await database.execute(
            select(LevelProgress, Level, Stage)
            .join(Level, Level.id == LevelProgress.level_id)
            .join(Stage, Stage.id == Level.stage_id)
            .where(
                LevelProgress.roadmap_id == selected.id,
                LevelProgress.is_active.is_(True),
            )
            .order_by(LevelProgress.completed_at.desc().nullsfirst(), Level.level_order)
        )
        level_rows = level_progress_result.all()
        current_row = next(
            (
                row
                for row in level_rows
                if row.LevelProgress.progress_status == ProgressStatus.IN_PROGRESS
            ),
            level_rows[0] if level_rows else None,
        )
        level_number = current_row.Level.level_order if current_row else 0
        current_stage = current_row.Stage.stage_name if current_row else None

        next_activity = None
        if detail_rows:
            approved_result = await database.execute(
                select(MissionSubmission.mission_id).where(
                    MissionSubmission.roadmap_id == selected.id,
                    MissionSubmission.user_id == user_id,
                    MissionSubmission.is_active.is_(True),
                    cast(MissionSubmission.ai_assessment_status, String) == "APPROVED",
                    MissionSubmission.mission_id.in_(unique_mission_ids),
                )
            )
            completed_ids = set(approved_result.scalars().all())
            incomplete = [
                row.Mission
                for row in detail_rows
                if row.Mission.id not in completed_ids
            ]
            if incomplete:
                next_activity = sorted(
                    incomplete,
                    key=lambda mission: (mission.mission_order, mission.mission_title),
                )[0].mission_title

        project_progression = {
            "project_id": selected.id,
            "project_name": selected.roadmap_name,
            "project_details": {
                "level": level_number,
                "category": domain_name,
                "current_stage": current_stage,
                "next_activity": next_activity,
            },
            "overall_progress": {"progress_percentage": progress_percentage},
            "mission_summary": {
                "completed_missions": completed_missions,
                "remaining_missions": max(total_missions - completed_missions, 0),
            },
        }

    roadmap_overview = await _build_roadmap_overview(database, user_id, roadmaps)
    achievements = await _build_achievements(database, user_id)
    events_overview = await _build_events(database, user_id)

    return {
        "kpi": {
            "daily_quest": daily_quest,
            "labx_points": user.labx_points,
            "labx_coins": None,
            "global_rank": global_rank,
            "domain_rank": domain_rank,
        },
        "project_progression": project_progression,
        "roadmap_overview": roadmap_overview,
        "achievements": achievements,
        "events_overview": events_overview,
    }


async def _build_roadmap_overview(
    database: AsyncSession,
    user_id: UUID,
    roadmaps: list[Roadmap],
) -> dict[str, Any]:
    """Aggregate roadmap coverage for all active user roadmaps."""
    roadmap_ids = [roadmap.id for roadmap in roadmaps]

    assessment_result = await database.execute(
        select(func.count(FounderAssessment.id)).where(
            FounderAssessment.user_id == user_id,
            cast(FounderAssessment.assessment_status, String) == "DRAFT",
            FounderAssessment.is_active.is_(True),
        )
    )
    assessments_in_progress = int(assessment_result.scalar_one())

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

    level_result = await database.execute(
        select(Level, Stage, LevelProgress)
        .join(Stage, Stage.id == Level.stage_id)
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
                LevelProgress.roadmap_id.in_(roadmap_ids),
                LevelProgress.is_active.is_(True),
            ),
        )
        .where(
            Level.is_active.is_(True),
            Stage.is_active.is_(True),
            RoadmapDetail.roadmap_id.in_(roadmap_ids),
            RoadmapDetail.user_id == user_id,
            RoadmapDetail.is_active.is_(True),
        )
        .distinct()
    )
    level_rows = level_result.all()

    total_level_result = await database.execute(
        select(func.count(func.distinct(Mission.level_id)))
        .select_from(RoadmapDetail)
        .join(Mission, Mission.id == RoadmapDetail.mission_id)
        .where(
            RoadmapDetail.roadmap_id.in_(roadmap_ids),
            RoadmapDetail.user_id == user_id,
            RoadmapDetail.is_active.is_(True),
        )
    )
    total_levels = int(total_level_result.scalar_one())

    completed_level_ids = {
        row.Level.id
        for row in level_rows
        if row.LevelProgress is not None
        and row.LevelProgress.progress_status == ProgressStatus.COMPLETED
    }
    covered_levels = len(completed_level_ids)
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
    for entry in sorted(stage_rows.values(), key=lambda item: item["stage_order"]):
        total = len(entry["level_ids"])
        completed = len(entry["completed_ids"])
        if completed == total and total:
            status = "Covered"
        elif completed:
            status = "Current"
        else:
            status = "Locked"
        stages.append(
            {
                "stage_uuid": entry["stage_uuid"],
                "stage_name": entry["stage_name"],
                "status": status,
                "levels_completed": completed,
                "total_levels": total,
                "progress_percentage": round(100.0 * completed / total, 2) if total else 0,
            }
        )

    covered_stages = sum(1 for stage in stages if stage["status"] == "Covered")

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


async def _build_achievements(database: AsyncSession, user_id: UUID) -> dict[str, Any]:
    """Aggregate earned and available achievements for the Dashboard."""
    total_result = await database.execute(
        select(func.count(Achievement.id)).where(Achievement.is_active.is_(True))
    )
    total = int(total_result.scalar_one())
    earned_result = await database.execute(
        select(func.count(UserAchievement.id)).where(
            UserAchievement.user_id == user_id,
            UserAchievement.is_active.is_(True),
        )
    )
    earned = int(earned_result.scalar_one())

    achievement_result = await database.execute(
        select(Achievement)
        .where(Achievement.is_active.is_(True))
        .order_by(Achievement.created_at.desc())
    )
    achievements = list(achievement_result.scalars().all())
    items = []
    for achievement in achievements:
        earned_result = await database.execute(
            select(UserAchievement).where(
                UserAchievement.user_id == user_id,
                UserAchievement.achievement_id == achievement.id,
                UserAchievement.is_active.is_(True),
            )
        )
        is_earned = earned_result.scalar_one_or_none() is not None
        items.append(
            {
                "achievement_uuid": achievement.id,
                "name": achievement.achievement_name,
                "description": achievement.description,
                "status": "EARNED" if is_earned else "NOT STARTED",
                "progress_percentage": 100 if is_earned else 0,
                "progress_label": "100% / 100%" if is_earned else "0% / 100%",
            }
        )

    return {
        "badges_earned": earned,
        "badges_remaining": max(total - earned, 0),
        "progress_percentage": round(100.0 * earned / total, 2) if total else 0,
        "items": items,
    }


async def _build_events(database: AsyncSession, user_id: UUID) -> dict[str, Any]:
    """Return the existing empty event overview until lifecycle rules are defined."""
    # Blocked: the authoritative ER does not define all event lifecycle values.
    # Do not expose or filter events using an unapproved PUBLISHED assumption.
    return {"events_list": {"for_you": [], "my_events": []}}
