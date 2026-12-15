"""Exercise leaderboard SQL on a disposable PostgreSQL connection with temporary tables."""

import asyncio
import os
from collections.abc import Awaitable, Callable
from datetime import datetime, timezone
from uuid import UUID

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from database.database import get_db_session
from main import app
from src.models.leaderboard_schemas import LeaderboardQuery
from src.repository.leaderboard_repository import get_activity
from src.service.auth_service import AuthenticatedUser, get_current_user
from src.service.leaderboard_service import get_leaderboard

LABX_TEST_DATABASE_URL = os.getenv("LABX_TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(
    not LABX_TEST_DATABASE_URL, reason="Set LABX_TEST_DATABASE_URL for PostgreSQL"
)

# Named UUIDs make the tie-break order explicit regardless of the order of insertion.
IDS = {
    key: UUID(int=index)
    for index, key in enumerate(
        [
            "viewer",
            "first",
            "second",
            "zoe",
            "leader",
            "ava",
            "mentor",
            "retired",
            "tech",
            "retail",
            "art",
            "discover",
            "build",
            "d1",
            "b2",
            "b3",
            "viewer_tech",
            "viewer_retail",
            "first_tech",
            "first_retail",
            "second_tech",
            "zoe_tech",
            "ava_art",
            "old_art",
        ],
        start=1,
    )
}

# Restrict even unqualified reads to temporary relations and PostgreSQL built-ins.
SEED = """
SET LOCAL search_path = pg_temp, pg_catalog;
SET LOCAL TIME ZONE 'UTC';
CREATE TEMP TABLE users (
    id uuid PRIMARY KEY, name text, username text, labx_points integer,
    assessment_completed boolean, role text, is_active boolean
);
INSERT INTO users VALUES
    (:leader, 'Xavier', 'xav', 1000, false, 'FOUNDER', true),
    (:ava, 'Ava', 'arts', 500, false, 'FOUNDER', true),
    (:zoe, 'Zoe', 'zoe', 100, true, 'FOUNDER', true),
    (:second, 'Noor', 'jet_2', 100, true, 'FOUNDER', true),
    (:first, 'Noor', 'alpha', 100, true, 'FOUNDER', true),
    (:viewer, 'Maya', 'maya', 10, true, 'FOUNDER', true),
    (:mentor, 'Mentor', 'mentor', 2000, true, 'MENTOR', true),
    (:retired, 'Inactive', 'inactive', 3000, true, 'FOUNDER', false);
CREATE TEMP TABLE domains (id uuid PRIMARY KEY, domain_name text, is_active boolean);
INSERT INTO domains VALUES (:tech, 'Tech', true), (:retail, 'Retail', true), (:art, 'Art', true);
CREATE TEMP TABLE roadmaps (
    id uuid PRIMARY KEY, user_id uuid, domain_id uuid, is_active boolean,
    created_at timestamp DEFAULT now()
);
INSERT INTO roadmaps (id, user_id, domain_id, is_active) VALUES
    (:viewer_tech, :viewer, :tech, true), (:viewer_retail, :viewer, :retail, true),
    (:first_tech, :first, :tech, true), (:first_retail, :first, :retail, true),
    (:second_tech, :second, :tech, true), (:zoe_tech, :zoe, :tech, true),
    (:ava_art, :ava, :art, true), (:old_art, :viewer, :art, false);
CREATE TEMP TABLE stages (id uuid PRIMARY KEY, stage_name text, stage_order smallint, is_active boolean);
INSERT INTO stages VALUES (:discover, 'Discover', 1, true), (:build, 'Build', 3, true);
CREATE TEMP TABLE levels (
    id uuid PRIMARY KEY, stage_id uuid, level_name text, level_order smallint, is_active boolean
);
INSERT INTO levels VALUES
    (:d1, :discover, 'Level 1', 1, true), (:b2, :build, 'Level 2', 2, true),
    (:b3, :build, 'Level 3', 3, true);
CREATE TEMP TABLE level_progress (
    roadmap_id uuid, level_id uuid, progress_status text, is_active boolean,
    started_at timestamp, completed_at timestamp
);
INSERT INTO level_progress (roadmap_id, level_id, progress_status, is_active) VALUES
    (:first_tech, :d1, 'IN_PROGRESS', true), (:first_retail, :d1, 'COMPLETED', true),
    (:first_retail, :b2, 'IN_PROGRESS', true), (:first_retail, :b3, 'LOCKED', true);
CREATE TEMP TABLE mission_submissions (
    id uuid DEFAULT gen_random_uuid(), mission_id uuid DEFAULT gen_random_uuid(),
    user_id uuid, roadmap_id uuid, submitted_at timestamp, ai_assessed_at timestamp,
    ai_assessment_status text, is_active boolean
);
INSERT INTO mission_submissions
    (user_id, roadmap_id, submitted_at, ai_assessed_at, ai_assessment_status, is_active)
VALUES
    (:viewer, :viewer_tech, CURRENT_DATE, NULL, 'APPROVED', true),
    (:viewer, :viewer_tech, CURRENT_DATE, NULL, 'APPROVED', true),
    (:viewer, :viewer_retail, CURRENT_DATE - 1, NULL, 'APPROVED', true),
    (:viewer, :viewer_retail, CURRENT_DATE - 2, NULL, 'REJECTED', true),
    (:viewer, :viewer_retail, CURRENT_DATE - 2, NULL, 'APPROVED', false),
    (:viewer, :viewer_tech, CURRENT_DATE - 3, NULL, 'APPROVED', true),
    (:second, :second_tech, NULL, CURRENT_DATE - 1, 'APPROVED', true),
    (:first, :first_tech, CURRENT_DATE - 5, NULL, 'APPROVED', true);
CREATE TEMP TABLE user_quests (
    user_uuid uuid, created_at timestamp, is_active boolean, quest_uuid uuid DEFAULT gen_random_uuid(),
    user_quest_description text DEFAULT 'Finished'
);
INSERT INTO user_quests (user_uuid, created_at, is_active) VALUES
    (:viewer, CURRENT_DATE, true), (:viewer, CURRENT_DATE, true),
    (:viewer, CURRENT_DATE - 2, true), (:viewer, CURRENT_DATE - 4, false),
    (:second, CURRENT_DATE - 1, true), (:second, CURRENT_DATE - 2, true),
    (:viewer, CURRENT_DATE - 5, true), (:ava, CURRENT_DATE, true);
INSERT INTO user_quests (user_uuid, created_at, is_active, user_quest_description) VALUES
    (:viewer, CURRENT_DATE - 4, true, NULL), (:viewer, CURRENT_DATE - 4, true, '  ');
"""


async def _global_and_domain(database: AsyncSession) -> None:
    """Global includes founders with no roadmap and domain scope counts each owner once."""
    result = await get_leaderboard(database, IDS["viewer"], LeaderboardQuery())
    assert [item.founder.id for item in result.rankings.items] == [
        IDS[name] for name in ("leader", "ava", "first", "second", "zoe", "viewer")
    ]
    leader = result.rankings.items[0]
    assert (leader.domain, leader.stage, leader.level) == (None, None, None)
    assert result.rankings.items[-1].is_current_user

    query = LeaderboardQuery(leaderboard_scope="domain")
    scoped = await get_leaderboard(database, IDS["viewer"], query)
    assert [item.global_rank for item in scoped.rankings.items] == [3, 4, 5, 6]
    assert scoped.kpi.model_dump() == {
        "ranked_founders": 4,
        "current_rank": 4,
        "leading_labx_score": 100,
        "your_labx_points": 10,
    }
    unassessed = await get_leaderboard(database, IDS["ava"], query)
    assert unassessed.rankings.total_items == 0
    assert unassessed.kpi.current_rank is None
    assert unassessed.kpi.your_labx_points == 500


async def _filters(database: AsyncSession) -> None:
    """All filters must match the same roadmap and its actual current level."""
    viewer = IDS["viewer"]
    query = LeaderboardQuery(
        domain=[IDS["tech"], IDS["retail"]], stage="Build", level=2
    )
    filtered = await get_leaderboard(database, viewer, query)
    (match,) = filtered.rankings.items
    assert (match.rank, match.global_rank, match.founder.id) == (1, 3, IDS["first"])
    assert (match.domain, match.stage, match.level) == ("Retail", "Build", "Level 2")
    assert getattr(filtered, "kpi", None) is None
    for query in (
        LeaderboardQuery(domain=[IDS["tech"]], stage="Build"),
        LeaderboardQuery(domain=[IDS["retail"]], level=1),
        LeaderboardQuery(level=3),
        LeaderboardQuery(search="%"),
    ):
        empty = await get_leaderboard(database, viewer, query)
        assert empty.rankings.items == [] and empty.rankings.total_items == 0
    for term, expected in (("  NoOR  ", [3, 4]), (" JET_2 ", [4])):
        result = await get_leaderboard(database, viewer, LeaderboardQuery(search=term))
        assert [item.global_rank for item in result.rankings.items] == expected
        assert [item.rank for item in result.rankings.items] == list(
            range(1, len(expected) + 1)
        )


async def _pulse(database: AsyncSession) -> None:
    """Count distinct streak dates, retain all approved missions and keep global points ranks."""
    query = LeaderboardQuery(leaderboard_scope="domain", type="labx_pulse")
    result = await get_leaderboard(database, IDS["viewer"], query)
    assert [
        (item.global_rank, item.current_streak_days, item.completed_missions)
        for item in result.rankings.items
    ] == [(6, 4, 4), (4, 2, 1), (3, 0, 1), (5, 0, 0)]
    assert result.kpi.current_rank == 1
    assert result.kpi.leading_labx_score == 100
    assert result.kpi.your_labx_points == 10


async def _global_pulse(database: AsyncSession) -> None:
    """Global Pulse includes roadmap-free founders and normalizes across all founders."""
    result = await get_leaderboard(
        database, IDS["viewer"], LeaderboardQuery(type="labx_pulse")
    )
    assert [item.global_rank for item in result.rankings.items] == [6, 1, 4, 2, 3, 5]
    assert result.kpi.ranked_founders == 6
    assert result.kpi.leading_labx_score == 1000
    assert result.rankings.items[1].domain is None


async def _completed_progress(database: AsyncSession) -> None:
    """In-progress wins over completed; without it, highest completed wins; locked loses."""
    await database.execute(
        text("""
        INSERT INTO level_progress (roadmap_id, level_id, progress_status, is_active)
        VALUES (:first_tech, :b3, 'COMPLETED', true),
               (:second_tech, :d1, 'COMPLETED', true),
               (:second_tech, :b2, 'COMPLETED', true),
               (:second_tech, :b3, 'LOCKED', true)
    """),
        IDS,
    )
    discover = await get_leaderboard(
        database,
        IDS["viewer"],
        LeaderboardQuery(domain=[IDS["tech"]], stage="Discover", level=1),
    )
    assert [item.founder.id for item in discover.rankings.items] == [IDS["first"]]
    build = await get_leaderboard(
        database,
        IDS["viewer"],
        LeaderboardQuery(domain=[IDS["tech"]], stage="Build", level=2),
    )
    assert [item.founder.id for item in build.rankings.items] == [IDS["second"]]
    assert build.rankings.items[0].level == "Level 2"


async def _streak_dates(database: AsyncSession) -> None:
    """UTC dates ignore the session time zone, future events, nulls and missed days."""
    today = datetime.now(timezone.utc).date()
    parameters = {**IDS, "today": today}
    await database.execute(text("SET LOCAL TIME ZONE 'Pacific/Honolulu'"))
    await database.execute(
        text("""
        INSERT INTO user_quests (user_uuid, created_at, is_active) VALUES
        (:zoe, CAST(:today AS date) + interval '30 minutes', true),
        (:zoe, CAST(:today AS date) - interval '30 minutes', true),
        (:zoe, CAST(:today AS date) - interval '2 days', true),
        (:zoe, CAST(:today AS date) - interval '4 days', true),
        (:zoe, CAST(:today AS date) + interval '1 day', true)
    """),
        parameters,
    )
    await database.execute(
        text("""
        INSERT INTO mission_submissions
            (user_id, roadmap_id, submitted_at, ai_assessment_status, is_active)
        VALUES (:zoe, :zoe_tech, NULL, 'APPROVED', true),
               (:zoe, :zoe_tech, CAST(:today AS date) - 2, 'PENDING', true),
               (:zoe, :zoe_tech, CAST(:today AS date) + 1, 'APPROVED', true)
    """),
        parameters,
    )
    activity = await get_activity(database, [IDS["zoe"], IDS["first"]], today)
    assert activity[IDS["zoe"]].current_streak_days == 3
    # Undated approved work counts as a mission, but never creates a streak date.
    assert activity[IDS["zoe"]].completed_missions == 1
    assert activity[IDS["first"]].current_streak_days == 0


async def _filtered_pulse_normalization(database: AsyncSession) -> None:
    """Filtering recomputes min/max; it can reverse Pulse order while preserving global rank."""
    await database.execute(text("DELETE FROM pg_temp.mission_submissions"))
    await database.execute(text("DELETE FROM pg_temp.user_quests"))
    await database.execute(
        text("""
        UPDATE pg_temp.users SET is_active = false
        WHERE id NOT IN (:viewer, :first, :leader)
    """),
        IDS,
    )
    await database.execute(
        text("""
        UPDATE pg_temp.users SET labx_points = 0, username = 'subset_maya'
        WHERE id = :viewer
    """),
        IDS,
    )
    await database.execute(
        text("""
        UPDATE pg_temp.users SET labx_points = 10, name = 'Aaron', username = 'subset_aaron'
        WHERE id = :first
    """),
        IDS,
    )
    await database.execute(
        text("""
        INSERT INTO user_quests (user_uuid, created_at, is_active)
        VALUES (:viewer, CURRENT_DATE, true), (:viewer, CURRENT_DATE - 1, true)
    """),
        IDS,
    )
    overview = await get_leaderboard(
        database, IDS["viewer"], LeaderboardQuery(type="labx_pulse")
    )
    assert [item.founder.id for item in overview.rankings.items] == [
        IDS["viewer"],
        IDS["leader"],
        IDS["first"],
    ]
    result = await get_leaderboard(
        database, IDS["viewer"], LeaderboardQuery(type="labx_pulse", search="subset")
    )
    assert [item.founder.id for item in result.rankings.items] == [
        IDS["first"],
        IDS["viewer"],
    ]
    assert [item.global_rank for item in result.rankings.items] == [2, 3]
    assert [item.rank for item in result.rankings.items] == [1, 2]


async def _inactive_roadmaps_and_domains(database: AsyncSession) -> None:
    """Inactive domain paths cannot qualify for scope or filters; global owners remain eligible."""
    await database.execute(
        text("UPDATE pg_temp.domains SET is_active = false WHERE id = :tech"), IDS
    )
    scoped = await get_leaderboard(
        database, IDS["viewer"], LeaderboardQuery(leaderboard_scope="domain")
    )
    assert [item.founder.id for item in scoped.rankings.items] == [
        IDS["first"],
        IDS["viewer"],
    ]
    assert {item.domain for item in scoped.rankings.items} == {"Retail"}
    global_result = await get_leaderboard(database, IDS["viewer"], LeaderboardQuery())
    assert global_result.rankings.total_items == 6
    second = next(
        item
        for item in global_result.rankings.items
        if item.founder.id == IDS["second"]
    )
    assert (second.domain, second.stage, second.level) == (None, None, None)


async def _http_to_postgres(database: AsyncSession) -> None:
    """Exercise FastAPI, the service and SQL together with a known test identity."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setitem(
            app.dependency_overrides, get_current_user, lambda: AuthenticatedUser(IDS["viewer"], "founder@example.org", True)
        )
        patch.setitem(app.dependency_overrides, get_db_session, lambda: database)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get(
                "/api/v1/leaderboard?type=labx_pulse&search=%40arts"
            )
            assert response.status_code == 200
            data = response.json()["data"]
            assert set(data) == {"rankings"}
            (item,) = data["rankings"]["items"]
            assert item["founder"]["username"] == "@arts"
            assert (item["rank"], item["global_rank"]) == (1, 2)
            assert (item["current_streak_days"], item["completed_missions"]) == (1, 0)
            response = await client.get(
                "/api/v1/leaderboard?leaderboard_scope=domain&type=labx"
            )
            overview = response.json()["data"]
            assert overview["kpi"]["current_rank"] == 4
            assert overview["rankings"]["total_items"] == 4
            assert "current_streak_days" not in overview["rankings"]["items"][0]


Check = Callable[[AsyncSession], Awaitable[None]]


async def _run_in_temp_schema(check: Check) -> None:
    """A fresh session rolls back the seed and closes its sole connection after each test."""
    if not (make_url(LABX_TEST_DATABASE_URL).database or "").startswith("labx_test_"):
        raise RuntimeError("PostgreSQL tests require a dedicated database named labx_test_*")
    engine = create_async_engine(LABX_TEST_DATABASE_URL)
    try:
        async with AsyncSession(engine) as database:
            for statement in SEED.split(";"):
                if statement.strip():
                    await database.execute(text(statement), IDS)
            await check(database)
    finally:
        await engine.dispose()


@pytest.mark.parametrize(
    "check",
    [
        _global_and_domain,
        _filters,
        _pulse,
        _global_pulse,
        _completed_progress,
        _streak_dates,
        _filtered_pulse_normalization,
        _inactive_roadmaps_and_domains,
        _http_to_postgres,
    ],
)
def test_leaderboard_postgres(check: Check) -> None:
    """Run each PostgreSQL scenario without requiring a pytest async plug-in."""
    asyncio.run(_run_in_temp_schema(check))
