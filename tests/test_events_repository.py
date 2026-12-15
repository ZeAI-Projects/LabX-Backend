import asyncio
import uuid
from datetime import date
from types import SimpleNamespace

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
