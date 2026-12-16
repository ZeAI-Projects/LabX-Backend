import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from database import get_db_session
from main import app
from src.repository import events_repository
from config import Settings
from src.controllers import events_controller
from src.routes import routes
from src.service.events_service import _event_card
from src.utils.auth import get_authenticated_labx_user


TEST_USER_ID = uuid.UUID("11111111-1111-4111-8111-111111111111")


@pytest.fixture
def client():
    async def fake_database_session():
        yield object()

    original = app.dependency_overrides.get(get_db_session)
    original_auth = app.dependency_overrides.get(get_authenticated_labx_user)
    app.dependency_overrides[get_db_session] = fake_database_session
    async def fake_authenticated_user():
        return TEST_USER_ID
    app.dependency_overrides[get_authenticated_labx_user] = fake_authenticated_user
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        if original is None:
            app.dependency_overrides.pop(get_db_session, None)
        else:
            app.dependency_overrides[get_db_session] = original
        if original_auth is None:
            app.dependency_overrides.pop(get_authenticated_labx_user, None)
        else:
            app.dependency_overrides[get_authenticated_labx_user] = original_auth


@pytest.fixture
def event():
    starts_at = datetime.now(timezone.utc) + timedelta(days=2)
    return SimpleNamespace(
        id=uuid.uuid4(),
        event_title="Founder Demo Day",
        description="A demo event",
        event_category_id=uuid.uuid4(),
        event_category=SimpleNamespace(name="Community"),
        event_format_id=None,
        event_format=None,
        eligibility=None,
        fee_type=None,
        fee_amount=None,
        has_prizes=None,
        has_benefits=None,
        is_sponsored=None,
        timezone="UTC",
        capacity=None,
        event_link_url=None,
        starts_at=starts_at,
        ends_at=starts_at + timedelta(hours=2),
        registration_deadline=starts_at - timedelta(hours=1),
        venue="Main Hall",
        guild_id=uuid.uuid4(),
    )


def _assert_success_envelope(response):
    assert response.status_code in (200, 201)
    body = response.json()
    assert {"status", "message", "data", "request_id", "timestamp"} <= body.keys()
    assert body["status"] == response.status_code
    return body


def test_post_events_returns_rows_kpis_filters_and_pagination(
    client, event, monkeypatch
):
    observed = {}

    async def fake_list(database, request, user_uuid):
        observed.update(request=request, user_uuid=user_uuid)
        return [event], 5

    async def fake_kpis(database, user_uuid):
        return {
            "live_and_upcoming_count": 8,
            "saved_events_count": 2,
            "my_registrations_count": 3,
        }

    async def fake_states(database, event_uuids, user_uuid):
        return {event.id: (True, False)}

    async def fake_organizers(database, event_uuids):
        return {event.id: ("LabX Community", "community@example.test")}

    monkeypatch.setattr(events_repository, "list_events", fake_list)
    monkeypatch.setattr(events_repository, "get_event_kpis", fake_kpis)
    monkeypatch.setattr(events_repository, "get_event_user_states", fake_states)
    monkeypatch.setattr(events_repository, "get_event_organizers", fake_organizers)

    response = client.post(
        "/api/v1/events",
        json={
            "scope": "UPCOMING",
            "search": "Founder",
            "filters": {
                "category": "Community",
                "location": "Hall",
                "sort_by": "soonest_first",
            },
            "pagination": {"page": 2, "page_size": 2},
        },
    )
    body = _assert_success_envelope(response)
    data = body["data"]

    assert data["events"][0]["event_uuid"] == str(event.id)
    assert data["events"][0]["event_name"] == "Founder Demo Day"
    assert data["events"][0]["organizer"] == "LabX Community"
    assert data["events"][0]["is_saved"] is True
    assert data["events"][0]["is_registered"] is False
    assert data["events"][0]["mode_of_event"] == "offline"
    assert data["events"][0]["fee"] == "Free"
    assert data["events"][0]["location"] == "Main Hall"
    assert data["kpi"] == {
        "live_and_upcoming_count": 8,
        "saved_events_count": 2,
        "my_registrations_count": 3,
        "participation_records_count": None,
    }
    assert data["pagination"] == {
        "page": 2,
        "page_size": 2,
        "total_items": 5,
        "total_pages": 3,
    }
    assert observed["request"].scope == "UPCOMING"
    assert observed["request"].search == "Founder"
    assert observed["request"].filters.category == "Community"
    assert observed["user_uuid"] == TEST_USER_ID


def test_post_events_reports_unverified_saved_and_participation_values(
    client, event, monkeypatch
):
    async def fake_list(database, request, user_uuid):
        return [event], 1

    async def fake_kpis(database, user_uuid):
        return {
            "live_and_upcoming_count": 1,
            "my_registrations_count": 0,
        }

    async def fake_states(database, event_uuids, user_uuid):
        return {event.id: (None, False)}

    async def fake_organizers(database, event_uuids):
        return {event.id: ("LabX Community", "community@example.test")}

    monkeypatch.setattr(events_repository, "list_events", fake_list)
    monkeypatch.setattr(events_repository, "get_event_kpis", fake_kpis)
    monkeypatch.setattr(events_repository, "get_event_user_states", fake_states)
    monkeypatch.setattr(events_repository, "get_event_organizers", fake_organizers)

    response = client.post(
        "/api/v1/events",
        json={
            "scope": "UPCOMING",
            "search": "",
            "filters": {},
            "pagination": {"page": 1, "page_size": 10},
        },
    )
    body = _assert_success_envelope(response)
    assert "saved_events_count" not in body["data"]["kpi"]
    assert "is_saved" not in body["data"]["events"][0]
    assert "saved-event schema unverified" in body["message"]
    assert "no verified participation source" in body["message"]


def test_get_event_returns_supported_details_and_user_state(
    client, event, monkeypatch
):
    async def fake_get_event(database, event_uuid):
        assert event_uuid == event.id
        return event

    async def fake_states(database, event_uuids, user_uuid):
        assert user_uuid == TEST_USER_ID
        return {event.id: (True, True)}

    async def fake_organizers(database, event_uuids):
        return {event.id: ("LabX Community", "community@example.test")}

    monkeypatch.setattr(events_repository, "get_event", fake_get_event)
    monkeypatch.setattr(events_repository, "get_event_user_states", fake_states)
    monkeypatch.setattr(events_repository, "get_event_organizers", fake_organizers)

    response = client.get(f"/api/v1/events/{event.id}")
    body = _assert_success_envelope(response)
    data = body["data"]
    assert data["event_name"] == event.event_title
    assert data["description"] == event.description
    assert data["location"] == event.venue
    assert data["organizer"] == "LabX Community"
    assert data["is_saved"] is True
    assert data["is_registered"] is True
    assert data["registration_status"] == "registered"
    assert data["mode_of_event"] == "offline"
    assert data["registration_channel"] == "On LabX"
    assert data["schedule"]["display_text"]
    assert data["registration_note"] is None
    assert data["saved_confirmation_message"] == "Event saved successfully."
    assert data["registered_confirmation_message"] == (
        "You are registered for this event."
    )
    assert data["contact"]["email"] == "community@example.test"


def test_event_card_formats_paid_online_event_fields(event):
    event.fee_type = "PAID"
    event.fee_amount = 5000
    event.event_format = SimpleNamespace(name="Online")
    event.event_link_url = "https://events.example.test"
    event.venue = "Meeting room available at the event"

    card, unsupported = _event_card(
        event,
        is_saved=True,
        is_registered=False,
        compact=False,
        organizer_name="LabX Community",
    )

    assert card["fee"] == "5,000"
    assert card["mode_of_event"] == "online"
    assert card["location"] == "Online · Meeting room available at the event"
    assert "mode_of_event" not in unsupported
    assert "location" not in unsupported


def test_get_event_missing_and_invalid_uuid(client, monkeypatch):
    async def no_event(database, event_uuid):
        return None

    monkeypatch.setattr(events_repository, "get_event", no_event)
    missing = client.get(f"/api/v1/events/{uuid.uuid4()}")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "NOT_FOUND"

    invalid = client.get("/api/v1/events/not-a-uuid")
    assert invalid.status_code == 422


def test_registration_create_and_duplicate_are_idempotent(client, event, monkeypatch):
    stored = {"registration": None, "writes": 0}

    async def fake_get_event(database, event_uuid):
        return event

    async def fake_get_registration(database, event_uuid, user_uuid):
        assert user_uuid == TEST_USER_ID
        return stored["registration"]

    async def fake_create_registration(database, event_uuid, user_uuid, guild_uuid):
        assert guild_uuid == event.guild_id
        stored["writes"] += 1
        stored["registration"] = object()
        return True

    monkeypatch.setattr(events_repository, "get_event", fake_get_event)
    monkeypatch.setattr(events_repository, "get_registration", fake_get_registration)
    monkeypatch.setattr(
        events_repository,
        "create_registration",
        fake_create_registration,
    )

    payload = {"event_uuid": str(event.id)}
    first = client.post("/api/v1/events/registrations", json=payload)
    second = client.post("/api/v1/events/registrations", json=payload)

    assert _assert_success_envelope(first)["data"]["event_uuid"] == str(event.id)
    assert first.status_code == 201
    assert second.status_code == 200
    assert stored["writes"] == 1


def test_registration_missing_event(client, monkeypatch):
    async def no_event(database, event_uuid):
        return None

    monkeypatch.setattr(events_repository, "get_event", no_event)
    response = client.post(
        "/api/v1/events/registrations",
        json={"event_uuid": str(uuid.uuid4())},
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


@pytest.mark.parametrize(
    ("is_saved", "expected_saved_at"),
    [(True, datetime(2026, 12, 11, tzinfo=timezone.utc).isoformat()),
     (False, None)],
)
def test_saved_and_unsaved_operations(
    client, event, monkeypatch, is_saved, expected_saved_at
):
    async def fake_get_event(database, event_uuid):
        return event

    async def fake_set_saved(database, event_uuid, user_uuid, requested_state):
        assert user_uuid == TEST_USER_ID
        assert requested_state is is_saved
        return (
            datetime(2026, 12, 11, tzinfo=timezone.utc)
            if is_saved
            else None
        )

    monkeypatch.setattr(events_repository, "get_event", fake_get_event)
    monkeypatch.setattr(events_repository, "set_saved_event", fake_set_saved)

    response = client.patch(
        "/api/v1/events/saved",
        json={
            "event_uuid": str(event.id),
            "is_saved": is_saved,
        },
    )
    data = _assert_success_envelope(response)["data"]
    assert data["is_saved"] is is_saved
    assert data["saved_at"] == expected_saved_at


def test_saved_request_rejects_client_user_id(client, monkeypatch):
    async def fail_if_called(*args, **kwargs):
        raise AssertionError("saved operation must not be attempted")

    monkeypatch.setattr(events_repository, "get_event", fail_if_called)
    response = client.patch(
        "/api/v1/events/saved",
        json={
            "event_uuid": str(uuid.uuid4()),
            "user_id": str(uuid.uuid4()),
            "is_saved": True,
        },
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_saved_write_reports_unprovisioned_table(client, event, monkeypatch):
    async def fake_get_event(database, event_uuid):
        return event

    async def unavailable(*args, **kwargs):
        raise events_repository.SavedEventsTableUnavailable("not provisioned")

    monkeypatch.setattr(events_repository, "get_event", fake_get_event)
    monkeypatch.setattr(events_repository, "set_saved_event", unavailable)
    response = client.patch(
        "/api/v1/events/saved",
        json={
            "event_uuid": str(event.id),
            "is_saved": True,
        },
    )
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "SCHEMA_NOT_AVAILABLE"


def test_database_failure_uses_events_error_envelope(client, monkeypatch):
    async def fail(*args, **kwargs):
        raise RuntimeError("database unavailable")

    monkeypatch.setattr(events_repository, "list_events", fail)
    response = client.post(
        "/api/v1/events",
        json={
            "scope": "UPCOMING",
            "search": "",
            "filters": {},
            "pagination": {"page": 1, "page_size": 10},
        },
    )
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_SERVER_ERROR"


@pytest.mark.parametrize(
    ("method", "path", "endpoint_name", "payload"),
    [
        (
            "post",
            "/api/v1/events",
            "list_events",
            {
                "scope": "UPCOMING",
                "search": "",
                "filters": {},
                "pagination": {"page": 1, "page_size": 10},
            },
        ),
        (
            "get",
            "/api/v1/events/11111111-1111-4111-8111-111111111111",
            "get_event_details",
            None,
        ),
        (
            "patch",
            "/api/v1/events/saved",
            "update_saved_event",
            {
                "event_uuid": "11111111-1111-4111-8111-111111111111",
                "is_saved": True,
            },
        ),
    ],
)
def test_events_routes_use_mock_user_without_bearer_token(
    client, monkeypatch, method, path, endpoint_name, payload
):
    observed = {}

    async def fake_endpoint(*args):
        observed["user_uuid"] = args[-1]
        return events_controller.events_success(
            status_code=200,
            message="Events retrieved successfully",
            data={},
        )

    monkeypatch.setattr(
        "src.utils.auth.get_settings",
        lambda: Settings(
            app_env="test",
            mock_auth_enabled=True,
            mock_user_id=str(TEST_USER_ID),
        ),
    )
    monkeypatch.setattr(routes, endpoint_name, fake_endpoint)
    app.dependency_overrides.pop(get_authenticated_labx_user, None)

    request = getattr(client, method)
    response = request(path, json=payload) if payload is not None else request(path)

    assert response.status_code == 200
    assert observed["user_uuid"] == TEST_USER_ID
