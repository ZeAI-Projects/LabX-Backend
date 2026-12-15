"""Exercise explicit legacy compatibility without creating normalized catalogs."""

from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from pydantic import ValidationError
from sqlalchemy import Boolean, Column, MetaData, String, Table, Text, Uuid, inspect, text

from config import Settings, get_settings
from database.database import base
from src.models.filter_model import Guild, GuildUser
from tests.test_filters import validate_response


@pytest.fixture
async def legacy_events(sessions):
    """Replace only disposable test event tables with the observed older schema."""
    legacy = Table(
        "events", MetaData(),
        Column("id", Uuid, primary_key=True, default=uuid4),
        Column("guild_id", Uuid), Column("event_category", String(100)),
        Column("venue", Text), Column("event_status", String(20), default="DRAFT"),
        Column("is_active", Boolean, default=True),
    )
    async with sessions.kw["bind"].begin() as connection:
        for name in ("events", "event_categories", "event_formats"):
            await connection.run_sync(base.metadata.tables[name].drop)
        await connection.run_sync(legacy.create)
    return legacy


@pytest.fixture
def legacy_mode(monkeypatch):
    """Choose compatibility server-side, independent of the caller's query."""
    monkeypatch.setenv("FILTER_EVENT_SCHEMA", "legacy")
    get_settings.cache_clear()


async def test_empty_legacy_database_returns_real_empty_lists(client, legacy_events, legacy_mode):
    result = validate_response(await client.get("/api/v1/filter"))
    assert result["events"]["categories"] == result["events"]["locations"] == []
    assert result["events"]["formats"] == [
        {"value": value, "label": value} for value in ("Online", "In person", "Hybrid")
    ]
    assert len(result["my_roadmap_status"]) == 5
    assert len(result["achievements"]["categories"]) == 6


async def test_legacy_event_choices_keep_visibility_and_exact_values(
    client, sessions, identity, legacy_events, legacy_mode,
):
    async with sessions.begin() as session:
        rows = []
        for category, venue, status, active in (
            ("Workshop", "Chennai", "PUBLISHED", True),
            ("Workshop", "Chennai", "PUBLISHED", True),
            ("custom_CAT", " Venue with spaces ", "PUBLISHED", True),
            ("Webinar", "  ", "PUBLISHED", True),
            ("  ", "Bengaluru", "PUBLISHED", True),
            (None, None, "PUBLISHED", True),
            ("Hidden draft", "Draft venue", "DRAFT", True),
            ("Hidden inactive", "Inactive venue", "PUBLISHED", False),
        ):
            rows.append({
                "id": uuid4(), "guild_id": None, "event_category": category, "venue": venue,
                "event_status": status, "is_active": active,
            })
        for category, venue, visibility, status, removed, member_active, guild_active in (
            ("Training", "Hyderabad", "PUBLIC", None, False, True, True),
            ("Mentoring", "Member venue", "PRIVATE", "APPROVED", False, True, True),
            ("Hidden pending", "Pending venue", "PRIVATE", "PENDING", False, True, True),
            ("Hidden rejected", "Rejected venue", "PRIVATE", "REJECTED", False, True, True),
            ("Hidden removed", "Removed venue", "PRIVATE", "APPROVED", True, True, True),
            ("Hidden membership", "Membership venue", "PRIVATE", "APPROVED", False, False, True),
            ("Hidden guild", "Guild venue", "PUBLIC", None, False, True, False),
            ("Hidden private", "Private venue", "PRIVATE", None, False, True, True),
        ):
            guild = Guild(visibility=visibility, is_active=guild_active)
            session.add(guild)
            await session.flush()
            if status:
                session.add(GuildUser(
                    guild_id=guild.id, user_id=identity.id, membership_status=status,
                    is_removed=removed, is_active=member_active,
                ))
            rows.append({
                "id": uuid4(), "guild_id": guild.id, "event_category": category,
                "venue": venue, "event_status": "PUBLISHED", "is_active": True,
            })
        await session.execute(legacy_events.insert(), rows)
    result = validate_response(await client.get("/api/v1/filter"))
    assert [option["value"] for option in result["events"]["categories"]] == [
        "custom_CAT", "Mentoring", "Training", "Webinar", "Workshop",
    ]
    assert [option["value"] for option in result["events"]["locations"]] == [
        " Venue with spaces ", "Bengaluru", "Chennai", "Hyderabad", "Member venue",
    ]


async def test_er_mode_does_not_silently_fall_back(client, legacy_events):
    validate_response(await client.get("/api/v1/filter"), 500)


async def test_legacy_schema_error_is_not_hidden(client, sessions, legacy_events, legacy_mode):
    async with sessions.begin() as session:
        await session.execute(text("ALTER TABLE events RENAME COLUMN event_category TO missing_category"))
    validate_response(await client.get("/api/v1/filter"), 500)


async def test_legacy_check_does_not_install_catalogs(sessions, legacy_events, legacy_mode):
    config = Config(str(Path(__file__).parents[1] / "alembic.ini"))

    def migrate(connection):
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
        tables = inspect(connection).get_table_names()
        assert "event_categories" not in tables
        assert "event_formats" not in tables
        columns = {column["name"] for column in inspect(connection).get_columns("events")}
        assert "event_category" in columns
        assert "event_category_id" not in columns

    async with sessions.kw["bind"].begin() as connection:
        await connection.run_sync(migrate)


def test_schema_mode_requires_a_supported_explicit_value():
    assert Settings(_env_file=None).filter_event_schema == "er113"
    with pytest.raises(ValidationError):
        Settings(_env_file=None, filter_event_schema="automatic")
