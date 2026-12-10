from uuid import UUID
from typing import Any

from sqlalchemy import DateTime, and_, case, cast, func, literal, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.dashboard_models import (
    Achievement,
    Event,
    EventRegistration,
    LevelProgress,
    Notification,
    NotificationType,
    ProgressStatus,
    REGISTRATION_STATUS_ENUM,
    RegistrationStatus,
    Roadmap,
    User,
    UserAchievement,
    UserRole,
)


async def get_dashboard(database: AsyncSession, user_id: str | None) -> dict[str, Any]:
    """Retrieve all Dashboard data for a validated Founder ID."""
    if user_id is None:
        return {}

    founder_id = UUID(user_id)
    user_query = select(
        User.id,
        User.name,
        User.role,
        User.labx_points,
        User.assessment_completed,
    ).where(
        User.id == founder_id,
        User.is_active.is_(True),
    )
    user_result = await database.execute(user_query)
    user = user_result.mappings().first()
    if user is None:
        return {}
    user_data = dict(user)
    if isinstance(user_data["role"], UserRole):
        user_data["role"] = user_data["role"].value

    roadmap_ready = (
        select(1)
        .select_from(LevelProgress)
        .where(
            LevelProgress.roadmap_id == Roadmap.id,
            LevelProgress.is_active.is_(True),
        )
        .correlate(Roadmap)
        .exists()
    )
    completed_progress = case(
        (LevelProgress.progress_status == ProgressStatus.COMPLETED, 1),
        else_=0,
    )
    progress_query = (
        select(
            Roadmap.id.label("project_id"),
            Roadmap.roadmap_name.label("project_name"),
            roadmap_ready.label("roadmap_ready"),
            func.coalesce(
                100.0
                * func.sum(completed_progress)
                / func.nullif(func.count(LevelProgress.id), 0),
                0,
            ).label("progress_percentage"),
        )
        .select_from(Roadmap)
        .outerjoin(
            LevelProgress,
            and_(
                LevelProgress.roadmap_id == Roadmap.id,
                LevelProgress.is_active.is_(True),
            ),
        )
        .where(
            Roadmap.user_id == founder_id,
            Roadmap.is_active.is_(True),
        )
        .group_by(Roadmap.id, Roadmap.roadmap_name)
        .order_by(Roadmap.created_at.desc())
    )
    progress_result = await database.execute(progress_query)
    project_progress = [dict(row) for row in progress_result.mappings().all()]

    earned_achievement = (
        select(1)
        .select_from(UserAchievement)
        .where(
            UserAchievement.achievement_id == Achievement.id,
            UserAchievement.user_id == founder_id,
            UserAchievement.is_active.is_(True),
        )
        .correlate(Achievement)
        .exists()
    )
    achievement_query = (
        select(
            Achievement.id.label("achievement_id"),
            Achievement.achievement_name.label("name"),
            Achievement.description,
            earned_achievement.label("earned"),
        )
        .where(Achievement.is_active.is_(True))
        .order_by(Achievement.created_at.desc())
    )
    achievement_result = await database.execute(achievement_query)
    achievements = [dict(row) for row in achievement_result.mappings().all()]

    event_start_date = func.coalesce(
        Event.starts_at,
        cast(Event.event_date, DateTime(timezone=False)) + Event.event_time,
    )
    registration_status = func.coalesce(
        EventRegistration.registration_status,
        literal(
            RegistrationStatus.NOT_REGISTERED,
            type_=REGISTRATION_STATUS_ENUM,
        ),
    )
    event_query = (
        select(
            Event.id.label("event_id"),
            Event.event_title.label("title"),
            event_start_date.label("start_date"),
            registration_status.label("registration_status"),
        )
        .select_from(Event)
        .outerjoin(
            EventRegistration,
            and_(
                EventRegistration.event_id == Event.id,
                EventRegistration.user_id == founder_id,
                EventRegistration.is_active.is_(True),
            ),
        )
        .where(
            Event.is_active.is_(True),
            or_(
                event_start_date >= func.current_timestamp(),
                EventRegistration.registration_status
                == RegistrationStatus.REGISTERED,
            ),
        )
        .order_by(event_start_date.asc())
    )
    event_result = await database.execute(event_query)
    events = [dict(row) for row in event_result.mappings().all()]
    for event in events:
        event_status = event["registration_status"]
        if isinstance(event_status, RegistrationStatus):
            event["registration_status"] = event_status.value

    activity_query = (
        select(
            Notification.id.label("activity_id"),
            Notification.title,
            func.coalesce(
                NotificationType.notification_type_name,
                "notification",
            ).label("activity_type"),
            Notification.created_at,
        )
        .select_from(Notification)
        .outerjoin(
            NotificationType,
            NotificationType.id == Notification.notification_type_id,
        )
        .where(
            Notification.user_id == founder_id,
            Notification.is_active.is_(True),
        )
        .order_by(Notification.created_at.desc())
        .limit(20)
    )
    activity_result = await database.execute(activity_query)
    recent_activity = [dict(row) for row in activity_result.mappings().all()]

    return {
        "user": user_data,
        "project_progress": project_progress,
        "achievements": achievements,
        "events": events,
        "recent_activity": recent_activity,
    }
