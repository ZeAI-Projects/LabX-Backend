"""Exercise the missing-table repair only inside an isolated PostgreSQL test schema."""

import os
import re
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, ProgrammingError

from src.models.leaderboard_schemas import LeaderboardQuery
from src.service.leaderboard_service import get_leaderboard

pytestmark = pytest.mark.skipif(
    not os.getenv("LABX_TEST_DATABASE_URL", "").startswith("postgresql"),
    reason="Requires isolated LABX_TEST_DATABASE_URL PostgreSQL database",
)
ROOT = Path(__file__).parents[1]


async def test_missing_quest_tables_repair_restores_pulse(sessions, identity):
    """Restore real ER tables, verify quest streaks, constraints, RLS and safe reruns."""
    async with sessions.begin() as session:
        schema = await session.scalar(text("SELECT current_schema()"))
        assert re.fullmatch(r"profile_test_[0-9a-f]{32}", schema)
        await session.execute(text("DROP TABLE user_quests"))
        script = (ROOT / "scripts/sql/install_missing_er113_quest_tables.sql").read_text(encoding="utf-8")
        # The test fixture creates and destroys this dedicated schema; never touch public.
        await session.execute(text(script.replace("public.", f'"{schema}".')))
        params = {"quest": uuid4(), "user": identity.id, "today": uuid4(), "yesterday": uuid4()}
        await session.execute(text("""
            INSERT INTO quests (id, name, reward, duration, created_at)
            VALUES (:quest, 'Test quest', 0, 'Daily', CURRENT_TIMESTAMP AT TIME ZONE 'UTC')
        """), params)
        await session.execute(text("""
            INSERT INTO user_quests (id, quest_uuid, user_uuid, user_quest_description, created_at)
            VALUES (:today, :quest, :user, 'Completed', CURRENT_TIMESTAMP AT TIME ZONE 'UTC'),
                (:yesterday, :quest, :user, 'Completed',
                 (CURRENT_TIMESTAMP AT TIME ZONE 'UTC') - INTERVAL '1 day')
        """), params)
        result = await get_leaderboard(session, identity.id, LeaderboardQuery(type="labx_pulse"))
        (item,) = result.rankings.items
        assert item.is_current_user
        assert item.current_streak_days == 2
        assert item.completed_missions == 0

        rls = (await session.execute(text("""
            SELECT relname, relrowsecurity FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = current_schema() AND relname IN ('quests', 'user_quests')
        """))).all()
        assert dict(rls) == {"quests": True, "user_quests": True}
        diagram = (ROOT / "Labx ER 1.13.puml").read_text(encoding="utf-8")
        for table in ("quests", "user_quests"):
            columns = set((await session.scalars(text("""
                SELECT column_name FROM information_schema.columns
                WHERE table_schema = current_schema() AND table_name = :table
            """), {"table": table})).all())
            section = re.search(r"entity\s+" + table + r"\s*\{(.*?)\n\s*\}", diagram, re.S).group(1)
            assert columns == set(re.findall(r"^\s*(\w+)\s*:", section, re.M))

        with pytest.raises(IntegrityError):
            async with session.begin_nested():
                await session.execute(text("""
                    INSERT INTO user_quests (id, quest_uuid, user_uuid, created_at)
                    VALUES (:id, :quest, :unknown_user, CURRENT_TIMESTAMP AT TIME ZONE 'UTC')
                """), {"id": uuid4(), "quest": params["quest"], "unknown_user": uuid4()})
        with pytest.raises(ProgrammingError):
            async with session.begin_nested():
                await session.execute(text(script.replace("public.", f'"{schema}".')))
        assert await session.scalar(text("SELECT count(*) FROM user_quests")) == 2
