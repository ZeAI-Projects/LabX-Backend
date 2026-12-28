import logging
from typing import Any
import uuid

from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.achievement_model import Achievement, User, UserAchievement


logger = logging.getLogger(__name__)


def _number(value: Any, default: float = 0) -> float:
    """Convert a database value to a number."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _normalize_achievement(
    achievement: Achievement,
    user_achievement_id: uuid.UUID | None,
    awarded_at: Any,
) -> dict[str, Any]:
    """Map ER achievement records to the Swagger response shape."""
    try:
        criteria = achievement.criteria or {}
        if not isinstance(criteria, dict):
            raise TypeError("Achievement criteria must be a JSON object")

        target_progress = _number(
            criteria.get("target_progress", criteria.get("target")),
            1,
        )
        if target_progress <= 0:
            target_progress = 1

        is_earned = user_achievement_id is not None
        current_progress = (
            target_progress
            if is_earned
            else _number(criteria.get("current_progress"))
        )
        stored_percentage = criteria.get("progress_percentage")
        progress_percentage = (
            _number(stored_percentage)
            if stored_percentage is not None
            else round(min(current_progress / target_progress * 100, 100), 2)
        )
        if is_earned:
            progress_percentage = 100

        requirement = criteria.get(
            "achievement_requirement",
            criteria.get("requirement", ""),
        )

        return {
            "achievement_uuid": str(achievement.id),
            "achievement_name": achievement.achievement_name,
            "description": achievement.description or "",
            "status": "Earned" if is_earned else "Unearned",
            "achievement_requirement": str(requirement),
            "current_progress": current_progress,
            "target_progress": target_progress,
            "progress_percentage": max(0, min(progress_percentage, 100)),
            "progress_unit": str(criteria.get("progress_unit", "")),
            "earned_at": awarded_at,
            "category": criteria.get("category"),
        }
    except Exception as exc:
        logger.exception("Unexpected error while normalizing achievement data")
        raise RuntimeError("Failed to normalize achievement data") from exc


async def get_achievements(
    database: AsyncSession,
    achievement_status: str | None = None,
    search: str | None = None,
    category: str | None = None,
    sort: str | None = None,
    page: int = 1,
    limit: int = 10,
    *,
    user_id: uuid.UUID,
) -> dict[str, Any]:
    """Get achievements and KPI summary from the database."""
    try:    
        user_achievement_join = and_(
            UserAchievement.achievement_id == Achievement.id,
            UserAchievement.user_id == user_id,
        )
        kpi_result = await database.execute(
            select(
                func.count(Achievement.id),
                func.count(UserAchievement.id),
            )
            .select_from(Achievement)
            .outerjoin(UserAchievement, user_achievement_join)
            .where(Achievement.is_active.is_(True))
        )
        total_achievement_count, total_earned_badges = kpi_result.one()
        total_unearned_badges = total_achievement_count - total_earned_badges

        achievement_filters = [Achievement.is_active.is_(True)]
        print(achievement_status,'status')
        if achievement_status == "Earned":
            achievement_filters.append(UserAchievement.id.is_not(None))
        elif achievement_status == "Unearned":
            achievement_filters.append(UserAchievement.id.is_(None))
        if category:
            achievement_filters.append(
                Achievement.criteria["category"].as_string() == category
            )
        if search:
            search_pattern = f"%{search}%"
            achievement_filters.append(
                or_(
                    Achievement.achievement_name.ilike(search_pattern),
                    Achievement.description.ilike(search_pattern),
                )
            )

        count_result = await database.execute(
            select(func.count(Achievement.id))
            .select_from(Achievement)
            .outerjoin(UserAchievement, user_achievement_join)
            .where(*achievement_filters)
        )
        total_count = count_result.scalar_one()

        achievement_query = (
            select(
                Achievement,
                UserAchievement.id,
                UserAchievement.awarded_at,
            )
            .outerjoin(UserAchievement, user_achievement_join)
            .where(*achievement_filters)
        )

        if sort == "highest_progress":
            target_progress = func.coalesce(
                Achievement.criteria["target_progress"].as_float(),
                Achievement.criteria["target"].as_float(),
                1.0,
            )
            target_progress = case(
                (target_progress > 0, target_progress),
                else_=1.0,
            )
            current_progress = func.coalesce(
                Achievement.criteria["current_progress"].as_float(),
                0.0,
            )
            calculated_percentage = func.coalesce(
                Achievement.criteria["progress_percentage"].as_float(),
                current_progress * 100.0 / target_progress,
                0.0,
            )
            normalized_percentage = func.least(
                100.0,
                func.greatest(0.0, calculated_percentage),
            )
            progress_order = case(
                (UserAchievement.id.is_not(None), 100.0),
                else_=normalized_percentage,
            )
            achievement_query = achievement_query.order_by(progress_order.desc())
        elif sort == "name_asc":
            achievement_query = achievement_query.order_by(
                func.lower(Achievement.achievement_name).asc()
            )
        elif sort == "name_desc":
            achievement_query = achievement_query.order_by(
                func.lower(Achievement.achievement_name).desc()
            )
        elif sort == "recently_earned":
            achievement_query = achievement_query.order_by(
                UserAchievement.awarded_at.desc().nulls_last()
            )

        offset = (page - 1) * limit
        achievement_query = achievement_query.offset(offset).limit(limit)
        result = await database.execute(
            achievement_query
        )
        rows = result.all()
        filtered_achievements = [
            _normalize_achievement(achievement, user_achievement_id, awarded_at)
            for achievement, user_achievement_id, awarded_at in rows
        ]

        user_points = await database.execute(
            select(User.labx_points).where(User.id == user_id)
        )
        labx_points = user_points.scalar_one_or_none() or 0
        return {
            "kpi": {
                "labx_points": labx_points,
                "total_earned_badges": total_earned_badges,
                "total_unearned_badges": total_unearned_badges,
            },
            "achievements": filtered_achievements,
            "pagination": {
                "page": page,
                "limit": limit,
                "total_count": total_count,
                "total_pages": (total_count + limit - 1) // limit,
            },
        }
    except Exception as exc:
        logger.exception("Unexpected error while fetching achievements for user")
        raise RuntimeError("Repository error while fetching achievements") from exc


async def get_achievement_by_uuid(
    database: AsyncSession,
    achievement_uuid: uuid.UUID,
    user_id: uuid.UUID,
) -> dict[str, Any] | None:
    """Get one achievement for a user using parameterized queries."""
    try:
        result = await database.execute(
            select(
                Achievement,
                UserAchievement.id,
                UserAchievement.awarded_at,
            )
            .outerjoin(
                UserAchievement,
                and_(
                    UserAchievement.achievement_id == Achievement.id,
                    UserAchievement.user_id == user_id,
                ),
            )
            .where(
                Achievement.id == achievement_uuid,
                Achievement.is_active.is_(True),
            )
            .limit(1)
        )
        row = result.first()
        if row is None:
            return None
        achievement, user_achievement_id, awarded_at = row
        return _normalize_achievement(
            achievement,
            user_achievement_id,
            awarded_at,
        )
    except Exception as exc:
        logger.exception("Unexpected error while fetching achievement details")
        raise RuntimeError("Repository error while fetching achievement") from exc
