import asyncio
import uuid
from datetime import date, datetime, timezone
from types import SimpleNamespace

import pytest

from src.models.event_model import Event, EventOrganizer, EventRegistration, SavedEvent
from src.models.events_schemas import EventsEventListRequest
from src.repository import events_repository
from src.repository.events_repository import list_events


class ScalarResult:
    def scalar_one(self):
        return 17


class RowResult:
    def __init__(self, rows):
        self.rows = rows

    def scalars(self):
        return self

    def all(self):
        return self.rows


class QueryCaptureSession:
    def __init__(self, rows):
        self.rows = rows
        self.statements = []

    async def execute(self, statement):
        self.statements.append(str(statement))
        if len(self.statements) == 1:
            return ScalarResult()
        return RowResult(self.rows)


class OrganizerResult:
    def __init__(self, rows):
        self.rows = rows

    def all(self):
        return self.rows


class OrganizerCaptureSession:
    def __init__(self, rows):
        self.rows = rows
        self.statement = None

    async def execute(self, statement):
        self.statement = str(statement)
        return OrganizerResult(self.rows)


class SavedSchemaResult:
    def __init__(self, value=None, rows=None):
        self.value = value
        self.rows = rows or []

    def scalar_one_or_none(self):
        return self.value

    def all(self):
        return self.rows


class SavedSchemaSession:
    def __init__(self, table_exists, foreign_keys=()):
        self.table_exists = table_exists
        self.foreign_keys = foreign_keys
        self.calls = 0

    async def execute(self, statement):
        self.calls += 1
        if self.calls == 1:
            return SavedSchemaResult("saved_events" if self.table_exists else None)
        return SavedSchemaResult(rows=self.foreign_keys)


class SequenceResult:
    def __init__(self, value=None, rows=()):
        self.value = value
        self.rows = list(rows)

    def scalar_one(self):
        return self.value

    def scalar_one_or_none(self):
        return self.value

    def scalars(self):
        return self

    def all(self):
        return self.rows


class MutationSession:
    def __init__(self, selected):
        self.selected = selected
        self.added = []
        self.deleted = []
        self.commits = 0

    async def execute(self, statement):
        return SequenceResult(value=self.selected)

    def add(self, item):
        self.added.append(item)

    def delete(self, item):
        self.deleted.append(item)

    async def commit(self):
        self.commits += 1


class ScalarCaptureSession:
    def __init__(self):
        self.statements = []

    async def execute(self, statement):
        self.statements.append(str(statement))
        return SequenceResult(value=1)


def test_events_foreign_keys_match_relationships_in_er():
    assert {
        foreign_key.target_fullname
        for foreign_key in Event.__table__.c.domain_id.foreign_keys
    } == {"domains.id"}
    assert {
        foreign_key.target_fullname
        for foreign_key in Event.__table__.c.event_organizer_id.foreign_keys
    } == {"event_organizers.id"}
    assert {
        foreign_key.target_fullname
        for foreign_key in EventRegistration.__table__.c.event_id.foreign_keys
    } == {"events.id"}
    assert {
        foreign_key.target_fullname
        for foreign_key in EventRegistration.__table__.c.user_id.foreign_keys
    } == {"users.id"}
    assert {
        foreign_key.target_fullname
        for foreign_key in EventRegistration.__table__.c.guild_id.foreign_keys
    } == {"guilds.id"}
    assert {
        foreign_key.target_fullname
        for foreign_key in EventOrganizer.__table__.c.user_id.foreign_keys
    } == {"users.id"}
    assert {
        foreign_key.target_fullname
        for foreign_key in EventOrganizer.__table__.c.event_id.foreign_keys
    } == {"events.id"}
    assert {
        foreign_key.target_fullname
        for foreign_key in Event.__table__.c.guild_id.foreign_keys
    } == {"guilds.id"}
    assert {
        foreign_key.target_fullname
        for foreign_key in Event.__table__.c.event_category_id.foreign_keys
    } == {"event_categories.id"}
    assert {
        foreign_key.target_fullname
        for foreign_key in Event.__table__.c.event_format_id.foreign_keys
    } == {"event_formats.id"}
    assert {
        foreign_key.target_fullname
        for foreign_key in SavedEvent.__table__.c.event_id.foreign_keys
    } == {"events.id"}
    assert {
        foreign_key.target_fullname
        for foreign_key in SavedEvent.__table__.c.user_id.foreign_keys
    } == {"users.id"}


def test_event_organizer_query_uses_er_user_relationship():
    event_uuid = uuid.uuid4()
    database = OrganizerCaptureSession(
        [(event_uuid, "LabX Community", "community@example.test")]
    )

    organizers = asyncio.run(
        events_repository.get_event_organizers(database, [event_uuid])
    )

    assert organizers[event_uuid] == (
        "LabX Community",
        "community@example.test",
    )
    assert "LEFT OUTER JOIN event_organizers" in database.statement
    assert "LEFT OUTER JOIN users" in database.statement


def test_saved_event_storage_requires_real_table_and_both_foreign_keys():
    absent = SavedSchemaSession(False)
    assert not asyncio.run(
        events_repository._saved_events_schema_supported(absent)
    )
    assert absent.calls == 1

    missing_user_fk = SavedSchemaSession(
        True,
        [("event_id", "public", "events", "id")],
    )
    assert not asyncio.run(
        events_repository._saved_events_schema_supported(missing_user_fk)
    )

    confirmed = SavedSchemaSession(
        True,
        [
            ("event_id", "public", "events", "id"),
            ("user_id", "public", "users", "id"),
        ],
    )
    assert asyncio.run(
        events_repository._saved_events_schema_supported(confirmed)
    )


def test_event_query_applies_supported_filters_scope_search_and_pagination():
    event = SimpleNamespace(id=uuid.uuid4())
    database = QueryCaptureSession([event])
    request = EventsEventListRequest(
        scope="UPCOMING",
        search="demo",
        filters={
            "category": "Community",
            "location": "Main Hall",
            "start_date": date(2026, 12, 1),
            "end_date": date(2026, 12, 31),
            "sort_by": "soonest_first",
        },
        pagination={"page": 3, "page_size": 5},
    )

    rows, total_items = asyncio.run(
        list_events(database, request, uuid.uuid4())
    )

    assert rows == [event]
    assert total_items == 17
    query = database.statements[1]
    assert "lower(events.event_title) LIKE lower" in query
    assert "lower(events.description) LIKE lower" in query
    assert "event_categories.name" in query
    assert "lower(events.venue) LIKE lower" in query
    assert "date(events.starts_at)" in query
    assert "date(events.ends_at)" in query
    assert "events.starts_at >" in query
    assert "ORDER BY events.starts_at ASC NULLS LAST" in query
    assert "LIMIT" in query and "OFFSET" in query
    assert "OFFSET" in query


def test_saved_event_model_matches_er_columns_and_constraint():
    assert set(SavedEvent.__table__.columns.keys()) == {
        "id",
        "event_id",
        "user_id",
        "is_saved",
        "is_active",
        "created_at",
        "created_by",
        "modified_at",
        "modified_by",
    }
    assert "saved_at" not in SavedEvent.__table__.columns
    assert any(
        set(constraint.columns.keys()) == {"event_id", "user_id"}
        for constraint in SavedEvent.__table__.constraints
        if constraint.__class__.__name__ == "UniqueConstraint"
    )


def test_saved_scope_filters_active_saved_records(monkeypatch):
    event = SimpleNamespace(id=uuid.uuid4())
    database = QueryCaptureSession([event])
    monkeypatch.setattr(
        events_repository,
        "_saved_events_schema_supported",
        lambda database: _return_true(),
    )
    request = EventsEventListRequest(
        scope="SAVED",
        search="",
        filters={},
        pagination={"page": 1, "page_size": 10},
    )

    asyncio.run(list_events(database, request, uuid.uuid4()))

    query = database.statements[1]
    assert "saved_events.is_saved IS true" in query
    assert "saved_events.is_active IS true" in query


@pytest.mark.parametrize("initial_saved", [True, False])
def test_set_saved_event_updates_existing_row_without_deleting(
    monkeypatch, initial_saved
):
    user_uuid = uuid.uuid4()
    existing = SimpleNamespace(
        created_at=datetime(2026, 12, 1),
        is_saved=initial_saved,
        is_active=True,
        modified_at=None,
        modified_by=None,
    )
    database = MutationSession(existing)
    monkeypatch.setattr(
        events_repository,
        "_saved_events_schema_supported",
        lambda database: _return_true(),
    )

    result = asyncio.run(
        events_repository.set_saved_event(
            database,
            uuid.uuid4(),
            user_uuid,
            False,
        )
    )

    assert result is None
    assert existing.is_saved is False
    assert existing.is_active is True
    assert existing.modified_at is not None
    assert existing.modified_by == user_uuid
    assert database.commits == 1
    assert database.deleted == []


def test_repeated_save_reuses_existing_saved_event(monkeypatch):
    user_uuid = uuid.uuid4()
    existing = SimpleNamespace(
        created_at=datetime(2026, 12, 1),
        is_saved=True,
        is_active=True,
        modified_at=None,
        modified_by=None,
    )
    database = MutationSession(existing)
    monkeypatch.setattr(
        events_repository,
        "_saved_events_schema_supported",
        lambda database: _return_true(),
    )

    saved_at = asyncio.run(
        events_repository.set_saved_event(
            database,
            uuid.uuid4(),
            user_uuid,
            True,
        )
    )

    assert saved_at == datetime(2026, 12, 1, tzinfo=timezone.utc)
    assert database.added == []
    assert existing.is_saved is True
    assert existing.is_active is True
    assert existing.modified_by == user_uuid


def test_set_saved_event_inserts_er_fields_and_returns_utc_created_time(monkeypatch):
    user_uuid = uuid.uuid4()
    database = MutationSession(None)
    monkeypatch.setattr(
        events_repository,
        "_saved_events_schema_supported",
        lambda database: _return_true(),
    )

    saved_at = asyncio.run(
        events_repository.set_saved_event(
            database,
            uuid.uuid4(),
            user_uuid,
            True,
        )
    )

    saved_event = database.added[0]
    assert saved_event.is_saved is True
    assert saved_event.is_active is True
    assert saved_event.created_by == user_uuid
    assert saved_event.created_at.tzinfo is None
    assert saved_at is not None and saved_at.tzinfo is not None
    assert saved_at.utcoffset().total_seconds() == 0
    assert database.commits == 1


def test_saved_user_state_query_ignores_unsaved_and_inactive_records(monkeypatch):
    event_uuid = uuid.uuid4()
    user_uuid = uuid.uuid4()
    database = QueryCaptureSession([])
    database.execute = _execute_saved_state_queries(database)
    monkeypatch.setattr(
        events_repository,
        "_saved_events_schema_supported",
        lambda database: _return_true(),
    )

    states = asyncio.run(
        events_repository.get_event_user_states(
            database,
            [event_uuid],
            user_uuid,
        )
    )

    assert states[event_uuid] == (False, False)
    saved_query = database.statements[1]
    assert "saved_events.is_saved IS true" in saved_query
    assert "saved_events.is_active IS true" in saved_query


def test_saved_kpi_counts_only_active_saved_records(monkeypatch):
    database = ScalarCaptureSession()
    monkeypatch.setattr(
        events_repository,
        "_saved_events_schema_supported",
        lambda database: _return_true(),
    )

    result = asyncio.run(events_repository.get_event_kpis(database, uuid.uuid4()))

    assert result["saved_events_count"] == 1
    saved_query = database.statements[2]
    assert "saved_events.is_saved IS true" in saved_query
    assert "saved_events.is_active IS true" in saved_query


def _execute_saved_state_queries(database):
    async def execute(statement):
        database.statements.append(str(statement))
        return SequenceResult(rows=[])

    return execute


async def _return_true():
    return True
