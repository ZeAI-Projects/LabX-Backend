
"""Repository operations for the LabX Leaderboard module."""

import logging
from dataclasses import dataclass
from datetime import date
from uuid import UUID

from sqlalchemy import String, case, cast, func, literal, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.leaderboard_model import UserQuest
from src.models.leaderboard_schemas import LeaderboardQuery
from src.models.profile_model import (
    Domain,
    Level,
    LevelProgress,
    MissionSubmission,
    ProgressStatus,
    Roadmap,
    Stage,
    User,
    UserRole,
)

logger = logging.getLogger(__name__)


# ============================================================
# LEADERBOARD DATA STRUCTURES
# ============================================================


@dataclass(frozen=True)
class Viewer:
    """Authenticated founder information."""

    points: int
    domains: list[UUID]


@dataclass(frozen=True)
class Candidate:
    """Founder information and representative roadmap details."""

    id: UUID
    name: str
    username: str
    points: int
    global_rank: int
    domain: str | None
    stage: str | None
    level: str | None


@dataclass(frozen=True)
class Activity:
    """Founder activity metrics used by LabX Pulse."""

    current_streak_days: int = 0
    completed_missions: int = 0


# ============================================================
# VIEWER
# ============================================================


async def get_viewer(
    database: AsyncSession,
    user_id: UUID,
) -> Viewer | None:
    """
    Retrieve the authenticated active founder and assessed roadmap domains.
    """

    try:
        viewer_statement = select(
            User.labx_points,
            User.assessment_completed,
        ).where(
            User.id == user_id,
            User.is_active.is_(True),
            User.role == UserRole.FOUNDER,
        )

        viewer_result = await database.execute(viewer_statement)
        viewer_row = viewer_result.mappings().one_or_none()

        if viewer_row is None:
            logger.debug(
                "Leaderboard viewer not found or inactive: %s",
                user_id,
            )
            return None

        domains: list[UUID] = []

        if viewer_row["assessment_completed"]:
            domain_statement = (
                select(Roadmap.domain_id)
                .select_from(Roadmap)
                .join(
                    Domain,
                    Domain.id == Roadmap.domain_id,
                )
                .where(
                    Roadmap.user_id == user_id,
                    Roadmap.is_active.is_(True),
                    Domain.is_active.is_(True),
                )
                .distinct()
            )

            domain_result = await database.execute(domain_statement)
            domains = list(domain_result.scalars().all())

        logger.debug(
            "Retrieved leaderboard viewer %s with %s eligible domains",
            user_id,
            len(domains),
        )

        return Viewer(
            points=viewer_row["labx_points"],
            domains=domains,
        )

    except Exception:
        logger.exception(
            "Error retrieving leaderboard viewer: %s",
            user_id,
        )
        raise


# ============================================================
# LEADERBOARD CANDIDATES
# ============================================================


async def get_candidates(
    database: AsyncSession,
    query: LeaderboardQuery,
    domains: list[UUID] | None,
) -> list[Candidate]:
    """
    Retrieve matching active founders and representative roadmaps.

    Global points rank is calculated before optional filters.
    Each founder appears only once.
    """

    try:
        # ----------------------------------------------------
        # 1. Active founders and global points ranking
        # ----------------------------------------------------

        founders_statement = (
            select(
                User.id.label("id"),
                User.name.label("name"),
                func.concat(
                    literal("@"),
                    func.ltrim(User.username, literal("@")),
                ).label("username"),
                User.labx_points.label("points"),
                func.row_number()
                .over(
                    order_by=(
                        User.labx_points.desc(),
                        func.lower(User.name).collate("C"),
                        User.id,
                    )
                )
                .label("global_rank"),
            )
            .where(
                User.is_active.is_(True),
                User.role == UserRole.FOUNDER,
            )
        )

        founders = founders_statement.cte("founders")

        # ----------------------------------------------------
        # 2. Representative progress per roadmap
        # ----------------------------------------------------

        in_progress_order = case(
            (
                LevelProgress.progress_status
                == ProgressStatus.IN_PROGRESS,
                1,
            ),
            else_=0,
        )

        progress_statement = (
            select(
                LevelProgress.roadmap_id.label("roadmap_id"),
                Stage.stage_name.label("stage_name"),
                Stage.stage_order.label("stage_order"),
                Level.level_order.label("level_order"),
                in_progress_order.label("in_progress"),
                func.row_number()
                .over(
                    partition_by=LevelProgress.roadmap_id,
                    order_by=(
                        in_progress_order.desc(),
                        Stage.stage_order.desc(),
                        Level.level_order.desc(),
                    ),
                )
                .label("progress_position"),
            )
            .select_from(LevelProgress)
            .join(
                Level,
                Level.id == LevelProgress.level_id,
            )
            .join(
                Stage,
                Stage.id == Level.stage_id,
            )
            .where(
                LevelProgress.is_active.is_(True),
                LevelProgress.progress_status.in_(
                    [
                        ProgressStatus.IN_PROGRESS,
                        ProgressStatus.COMPLETED,
                    ]
                ),
                Level.is_active.is_(True),
                Stage.is_active.is_(True),
            )
        )

        progress_rows = progress_statement.cte("progress_rows")

        progress = (
            select(
                progress_rows.c.roadmap_id,
                progress_rows.c.stage_name,
                progress_rows.c.stage_order,
                progress_rows.c.level_order,
                progress_rows.c.in_progress,
            )
            .where(
                progress_rows.c.progress_position == 1,
            )
            .cte("progress")
        )

        # ----------------------------------------------------
        # 3. Active roadmap paths
        # ----------------------------------------------------

        paths_statement = (
            select(
                Roadmap.id.label("id"),
                Roadmap.user_id.label("user_id"),
                Roadmap.domain_id.label("domain_id"),
                Roadmap.created_at.label("created_at"),
                Domain.domain_name.label("domain_name"),
                progress.c.stage_name.label("stage_name"),
                progress.c.stage_order.label("stage_order"),
                progress.c.level_order.label("level_order"),
                progress.c.in_progress.label("in_progress"),
            )
            .select_from(Roadmap)
            .join(
                Domain,
                Domain.id == Roadmap.domain_id,
            )
            .outerjoin(
                progress,
                progress.c.roadmap_id == Roadmap.id,
            )
            .where(
                Roadmap.is_active.is_(True),
                Domain.is_active.is_(True),
            )
        )

        paths = paths_statement.cte("paths")

        # ----------------------------------------------------
        # 4. Optional filters
        # ----------------------------------------------------

        conditions = []

        if domains is not None:
            conditions.append(
                paths.c.domain_id.in_(domains)
            )

        if query.stage is not None:
            conditions.append(
                paths.c.stage_name == query.stage
            )

        if query.level is not None:
            conditions.append(
                paths.c.level_order == query.level
            )

        if query.search is not None:
            search_term = query.search.lower()

            conditions.append(
                (
                    func.strpos(
                        func.lower(founders.c.name),
                        search_term,
                    )
                    > 0
                )
                |
                (
                    func.strpos(
                        func.lower(founders.c.username),
                        search_term,
                    )
                    > 0
                )
            )

        # ----------------------------------------------------
        # 5. Representative roadmap per founder
        # ----------------------------------------------------

        matching_statement = (
            select(
                founders.c.id,
                founders.c.name,
                founders.c.username,
                founders.c.points,
                founders.c.global_rank,
                paths.c.domain_name.label("domain"),
                paths.c.stage_name.label("stage"),
                case(
                    (
                        paths.c.level_order.is_not(None),
                        func.concat(
                            literal("Level "),
                            cast(paths.c.level_order, String),
                        ),
                    ),
                    else_=None,
                ).label("level"),
                func.row_number()
                .over(
                    partition_by=founders.c.id,
                    order_by=(
                        paths.c.in_progress.desc().nulls_last(),
                        paths.c.stage_order.desc().nulls_last(),
                        paths.c.level_order.desc().nulls_last(),
                        paths.c.created_at.desc().nulls_last(),
                        paths.c.id.asc().nulls_last(),
                    ),
                )
                .label("representative_position"),
            )
            .select_from(founders)
            .outerjoin(
                paths,
                paths.c.user_id == founders.c.id,
            )
        )

        if conditions:
            matching_statement = matching_statement.where(*conditions)

        matching = matching_statement.cte("matching")

        # ----------------------------------------------------
        # 6. Final candidate results
        # ----------------------------------------------------

        statement = (
            select(
                matching.c.id,
                matching.c.name,
                matching.c.username,
                matching.c.points,
                matching.c.global_rank,
                matching.c.domain,
                matching.c.stage,
                matching.c.level,
            )
            .where(
                matching.c.representative_position == 1,
            )
            .order_by(
                matching.c.global_rank,
            )
        )

        result = await database.execute(statement)

        candidates = [
            Candidate(**row)
            for row in result.mappings().all()
        ]

        logger.debug(
            "Retrieved %s leaderboard candidates",
            len(candidates),
        )

        return candidates

    except Exception:
        logger.exception(
            "Error retrieving leaderboard candidates",
        )
        raise


# ============================================================
# LEADERBOARD ACTIVITY
# ============================================================


async def get_activity(
    database: AsyncSession,
    ids: list[UUID],
    today: date,
) -> dict[UUID, Activity]:
    """
    Retrieve completed mission counts and current activity streaks.

    Approved active mission submissions contribute to completed mission
    counts. Nonblank active quest responses contribute activity dates.

    Undated approved submissions count as completed missions but do not
    contribute activity dates. Future mission dates are excluded.
    """

    if not ids:
        return {}

    try:
        # ----------------------------------------------------
        # 1. Initialize activity for requested founders
        # ----------------------------------------------------

        activity_dates: dict[UUID, set[date]] = {
            user_id: set()
            for user_id in ids
        }

        completed_missions: dict[UUID, int] = {
            user_id: 0
            for user_id in ids
        }

        # ----------------------------------------------------
        # 2. Approved active mission submissions
        # ----------------------------------------------------

        mission_statement = select(
            MissionSubmission.user_id,
            MissionSubmission.submitted_at,
            MissionSubmission.ai_assessed_at,
        ).where(
            MissionSubmission.user_id.in_(ids),
            MissionSubmission.is_active.is_(True),
            MissionSubmission.ai_assessment_status == "APPROVED",
        )

        mission_result = await database.execute(mission_statement)

        for row in mission_result:
            user_id = row.user_id

            activity_timestamp = (
                row.submitted_at
                or row.ai_assessed_at
            )

            # Undated approved submissions count as completed missions.
            if activity_timestamp is None:
                completed_missions[user_id] += 1
                continue

            activity_day = activity_timestamp.date()

            # Future submissions must not count.
            if activity_day > today:
                continue

            completed_missions[user_id] += 1
            activity_dates[user_id].add(activity_day)

        # ----------------------------------------------------
        # 3. Active quest responses
        # ----------------------------------------------------

        quest_statement = select(
            UserQuest.user_uuid,
            UserQuest.created_at,
            UserQuest.user_quest_description,
        ).where(
            UserQuest.user_uuid.in_(ids),
            UserQuest.is_active.is_(True),
        )

        quest_result = await database.execute(quest_statement)

        for row in quest_result:
            description = row.user_quest_description

            if not description or not description.strip():
                continue

            if row.created_at is not None:
                activity_dates[row.user_uuid].add(
                    row.created_at.date()
                )

        # ----------------------------------------------------
        # 4. Calculate current activity streaks
        # ----------------------------------------------------

        activity: dict[UUID, Activity] = {}

        for user_id in ids:
            valid_dates = sorted(
                (
                    activity_day
                    for activity_day in activity_dates[user_id]
                    if activity_day <= today
                ),
                reverse=True,
            )

            current_streak = 0

            if valid_dates:
                latest_activity = valid_dates[0]

                # A streak remains current if the latest activity
                # occurred today or yesterday.
                if (today - latest_activity).days <= 1:
                    expected_day = latest_activity

                    for activity_day in valid_dates:
                        if activity_day != expected_day:
                            break

                        current_streak += 1
                        expected_day = date.fromordinal(
                            expected_day.toordinal() - 1
                        )

            activity[user_id] = Activity(
                current_streak_days=current_streak,
                completed_missions=completed_missions[user_id],
            )

        logger.debug(
            "Retrieved activity metrics for %s leaderboard founders",
            len(activity),
        )

        return activity

    except Exception:
        logger.exception(
            "Error retrieving leaderboard activity for %s founders",
            len(ids),
        )
        raise
