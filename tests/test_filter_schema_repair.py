"""Test the legacy event repair only in a disposable PostgreSQL schema."""

import os
import re
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError

from src.models.filter_schemas import FilterQuery
from src.service.filter_service import get_filter_options

pytestmark = pytest.mark.skipif(
    not os.getenv("LABX_TEST_DATABASE_URL", "").startswith("postgresql"),
    reason="Requires isolated LABX_TEST_DATABASE_URL PostgreSQL database",
)
ROOT = Path(__file__).parents[1]


async def legacy_events(session):
    """Reproduce the observed missing catalogs/foreign keys in the test schema."""
    schema = await session.scalar(text("SELECT current_schema()"))
    assert re.fullmatch(r"profile_test_[0-9a-f]{32}", schema)
    for table in ("events", "event_categories", "event_formats"):
        await session.execute(text(f"DROP TABLE {table}"))
    await session.execute(text("""
        CREATE TABLE events (
            id UUID PRIMARY KEY, guild_id UUID NULL,
            event_category VARCHAR(100) NOT NULL,
            venue TEXT NULL, event_status VARCHAR(20) DEFAULT 'DRAFT' NOT NULL,
            is_active BOOLEAN DEFAULT TRUE NOT NULL
        )
    """))
    script = (ROOT / "scripts/sql/install_missing_er113_event_filters.sql").read_text(encoding="utf-8")
    return script.replace("public.", f'"{schema}".')


async def test_event_repair_restores_filter_and_preserves_legacy_column(sessions, identity):
    async with sessions.begin() as session:
        script = await legacy_events(session)
        await session.execute(text(script))
        result = await get_filter_options(session, identity.id, FilterQuery())
        assert result.events.categories == result.events.formats == result.events.locations == []
        diagram = (ROOT / "Labx ER 1.13.puml").read_text(encoding="utf-8")
        for table in ("event_categories", "event_formats"):
            columns = set(await session.scalars(text("""
                SELECT column_name FROM information_schema.columns
                WHERE table_schema=current_schema() AND table_name=:table
            """), {"table": table}))
            section = re.search(r"entity\s+" + table + r"\s*\{(.*?)\n\s*\}", diagram, re.S).group(1)
            assert columns == set(re.findall(r"^\s*(\w+)\s*:", section, re.M))
        rls = dict((await session.execute(text("""
            SELECT relname, relrowsecurity FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
            WHERE n.nspname=current_schema() AND relname IN ('event_categories','event_formats')
        """))).all())
        assert rls == {"event_categories": True, "event_formats": True}
        with pytest.raises(DBAPIError):
            async with session.begin_nested():
                await session.execute(text(script))
        category, event_format = uuid4(), uuid4()
        await session.execute(text("""
            INSERT INTO event_categories (id, category_name, display_order, created_at)
            VALUES (:id, 'Workshop', 1, CURRENT_TIMESTAMP AT TIME ZONE 'UTC')
        """), {"id": category})
        await session.execute(text("""
            INSERT INTO event_formats (id, format_name, display_order, created_at)
            VALUES (:id, 'Online', 1, CURRENT_TIMESTAMP AT TIME ZONE 'UTC')
        """), {"id": event_format})
        for invalid_category in (None, uuid4()):
            with pytest.raises(IntegrityError):
                async with session.begin_nested():
                    await session.execute(text("""
                        INSERT INTO events (id, event_category, event_category_id)
                        VALUES (:id, 'legacy category', :category)
                    """), {"id": uuid4(), "category": invalid_category})
        await session.execute(text("""
            INSERT INTO events (id, event_category, event_category_id, event_format_id, venue, event_status)
            VALUES (:id, 'legacy category', :category, :format, 'Chennai', 'PUBLISHED')
        """), {"id": uuid4(), "category": category, "format": event_format})
        result = await get_filter_options(session, identity.id, FilterQuery())
        assert [option.label for option in result.events.categories] == ["Workshop"]
        assert [option.label for option in result.events.formats] == ["Online"]
        assert [option.label for option in result.events.locations] == ["Chennai"]
        assert await session.scalar(text("SELECT event_category FROM events")) == "legacy category"


async def test_event_repair_refuses_nonempty_legacy_table(sessions):
    async with sessions.begin() as session:
        script = await legacy_events(session)
        await session.execute(text("INSERT INTO events (id, event_category) VALUES (:id, 'existing')"), {"id": uuid4()})
        with pytest.raises(DBAPIError, match="requires an empty events table"):
            async with session.begin_nested():
                await session.execute(text(script))
        assert await session.scalar(text("SELECT count(*) FROM events")) == 1
        assert await session.scalar(text("SELECT to_regclass(current_schema() || '.event_categories')")) is None


async def test_event_repair_is_atomic_if_a_catalog_already_exists(sessions):
    async with sessions.begin() as session:
        script = await legacy_events(session)
        await session.execute(text("CREATE TABLE event_formats (note TEXT)"))
        await session.execute(text("INSERT INTO event_formats VALUES ('preserve')"))
        with pytest.raises(DBAPIError):
            async with session.begin_nested():
                await session.execute(text(script))
        assert await session.scalar(text("SELECT note FROM event_formats")) == "preserve"
        assert await session.scalar(text("SELECT to_regclass(current_schema() || '.event_categories')")) is None
        assert not await session.scalar(text("""
            SELECT EXISTS (SELECT 1 FROM information_schema.columns
                WHERE table_schema=current_schema() AND table_name='events' AND column_name='event_category_id')
        """))
