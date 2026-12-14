"""Read-only, parameterized PostgreSQL queries for the founder leaderboard."""

from dataclasses import dataclass
from datetime import date
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.leaderboard_schemas import LeaderboardQuery


@dataclass(frozen=True)
class Viewer:
    points: int
    domains: list[UUID]


@dataclass(frozen=True)
class Candidate:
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
    current_streak_days: int = 0
    completed_missions: int = 0


_VIEWER = text("""
    SELECT u.labx_points AS points, ARRAY(
        SELECT DISTINCT r.domain_id
        FROM roadmaps r JOIN domains d ON d.id = r.domain_id
        WHERE u.assessment_completed AND r.user_id = u.id
          AND r.is_active AND d.is_active
    ) AS domains
    FROM users u
    WHERE u.id = :user_id AND u.is_active AND u.role = 'FOUNDER'
""")

# Compute points ranks before applying any filters. Resolve progress per roadmap
# first, so a past or locked level cannot qualify a founder for a current level.
_CANDIDATES = text("""
    WITH founders AS (
        SELECT id, name, '@' || ltrim(username, '@') AS username,
               labx_points AS points,
               row_number() OVER (
                   ORDER BY labx_points DESC, lower(name) COLLATE "C", id
               ) AS global_rank
        FROM users
        WHERE is_active AND role = 'FOUNDER'
    ), progress AS (
        SELECT DISTINCT ON (p.roadmap_id)
               p.roadmap_id, s.stage_name, s.stage_order, l.level_order,
               p.progress_status = 'IN_PROGRESS' AS in_progress
        FROM level_progress p
        JOIN levels l ON l.id = p.level_id AND l.is_active
        JOIN stages s ON s.id = l.stage_id AND s.is_active
        WHERE p.is_active AND p.progress_status IN ('IN_PROGRESS', 'COMPLETED')
        ORDER BY p.roadmap_id, in_progress DESC, s.stage_order DESC, l.level_order DESC
    ), paths AS (
        SELECT r.id, r.user_id, r.domain_id, r.created_at, d.domain_name,
               p.stage_name, p.stage_order, p.level_order, p.in_progress
        FROM roadmaps r
        JOIN domains d ON d.id = r.domain_id AND d.is_active
        LEFT JOIN progress p ON p.roadmap_id = r.id
        WHERE r.is_active
    ), matching AS (
        SELECT DISTINCT ON (f.id) f.*, p.domain_name AS domain, p.stage_name AS stage,
               'Level ' || p.level_order AS level
        FROM founders f
        LEFT JOIN paths p ON p.user_id = f.id
        WHERE (CAST(:domains AS uuid[]) IS NULL OR p.domain_id = ANY(CAST(:domains AS uuid[])))
          AND (CAST(:stage AS text) IS NULL OR p.stage_name = :stage)
          AND (CAST(:level AS integer) IS NULL OR p.level_order = :level)
          AND (CAST(:search AS text) IS NULL
               OR strpos(lower(f.name), lower(:search)) > 0
               OR strpos(lower(f.username), lower(:search)) > 0)
        ORDER BY f.id, p.in_progress DESC NULLS LAST, p.stage_order DESC NULLS LAST,
                 p.level_order DESC NULLS LAST, p.created_at DESC, p.id
    )
    SELECT * FROM matching ORDER BY global_rank
""")

# ER 1.13 stores UTC timestamps without time zones. A nonblank quest response
# is the existing completion convention; the ER has no completion status/date.
# Group both sources into one row per activity date. After a gap the date
# difference will always exceed the row offset, even on older consecutive days.
_ACTIVITY = text("""
    WITH events AS (
        SELECT user_id, CAST(coalesce(submitted_at, ai_assessed_at) AS date) AS day,
               1 AS missions
        FROM mission_submissions
        WHERE is_active AND ai_assessment_status = 'APPROVED'
          AND user_id = ANY(CAST(:ids AS uuid[]))
        UNION ALL
        SELECT user_uuid, CAST(created_at AS date), 0
        FROM user_quests
        WHERE is_active AND user_quest_description ~ '[^[:space:]]'
          AND user_uuid = ANY(CAST(:ids AS uuid[]))
    ), daily AS (
        SELECT user_id, day, sum(missions) AS missions
        FROM events
        GROUP BY user_id, day
    ), numbered AS (
        SELECT user_id, day, missions, max(day) OVER (PARTITION BY user_id) AS latest,
               row_number() OVER (PARTITION BY user_id ORDER BY day DESC NULLS LAST) AS position
        FROM daily
        WHERE day IS NULL OR day <= CAST(:today AS date)
    )
    SELECT user_id, CAST(sum(missions) AS bigint) AS completed_missions,
           count(*) FILTER (
               WHERE latest >= CAST(:today AS date) - 1
                 AND latest - day = position - 1
           ) AS current_streak_days
    FROM numbered
    GROUP BY user_id
""")


async def get_viewer(database: AsyncSession, user_id: UUID) -> Viewer | None:
    """Find the active caller and their eligible assessed roadmap domains."""
    result = await database.execute(_VIEWER, {"user_id": user_id})
    row = result.mappings().one_or_none()
    return Viewer(**row) if row else None


async def get_candidates(
    database: AsyncSession, query: LeaderboardQuery, domains: list[UUID] | None
) -> list[Candidate]:
    """Return each matching founder once with a single representative roadmap."""
    result = await database.execute(
        _CANDIDATES,
        {
            "domains": domains,
            "stage": query.stage,
            "level": query.level,
            "search": query.search,
        },
    )
    return [Candidate(**row) for row in result.mappings().all()]


async def get_activity(
    database: AsyncSession, ids: list[UUID], today: date
) -> dict[UUID, Activity]:
    """Fetch activity for the whole Pulse population in one database call."""
    result = await database.execute(_ACTIVITY, {"ids": ids, "today": today})
    return {
        row["user_id"]: Activity(row["current_streak_days"], row["completed_missions"])
        for row in result.mappings().all()
    }
