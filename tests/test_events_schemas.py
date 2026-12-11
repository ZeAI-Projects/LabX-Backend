import uuid
import asyncio

import pytest
from fastapi import Request
from pydantic import ValidationError

from src.controllers.events_controller import update_saved_event
from src.controllers import events_controller
from src.routes.routes import router
from database import get_db_session

from src.models.events_schemas import (
    EventsEventListRequest,
    EventsRegistrationRequest,
    EventsSavedRequest,
)


def test_registration_request_accepts_only_event_uuid():
    event_uuid = uuid.uuid4()
    model = EventsRegistrationRequest(event_uuid=event_uuid)
    assert model.event_uuid == event_uuid

    with pytest.raises(ValidationError):
        EventsRegistrationRequest(event_uuid=event_uuid, user_id=uuid.uuid4())


def test_saved_request_accepts_only_documented_fields():
    model = EventsSavedRequest(
        event_uuid=uuid.uuid4(),
        user_id=str(uuid.uuid4()),
        is_saved=True,
    )
    assert model.is_saved is True


def test_event_list_request_validates_scope_search_and_pagination():
    model = EventsEventListRequest(
        scope="UPCOMING",
        search="",
        filters={"sort_by": "soonest_first"},
        pagination={"page": 1, "page_size": 10},
    )
    assert model.pagination.page_size == 10

    with pytest.raises(ValidationError):
        EventsEventListRequest(
            scope="INVALID",
            search="",
            filters={},
            pagination={"page": 0, "page_size": 101},
        )


def test_events_endpoints_do_not_require_authorization_header():
    event_routes = [
        route for route in router.routes
        if getattr(route, "path", "").startswith("/api/v1/events")
    ]
    assert len(event_routes) == 4
    assert all(not route.dependant.header_params for route in event_routes)
    assert all(
        any(dependency.call is get_db_session for dependency in route.dependant.dependencies)
        for route in event_routes
    )


def test_list_events_passes_shared_mock_user_id(monkeypatch):
    observed = {}

    async def fake_list(database, request, user_uuid):
        observed["user_uuid"] = user_uuid
        return {"kpi": {}, "events": [], "pagination": {}}, [
            "kpi.participation_records_count"
        ]

    monkeypatch.setattr(events_controller.events_service, "list_events", fake_list)
    request = _json_request(
        "POST",
        "/api/v1/events",
        '{"scope":"UPCOMING","search":"","filters":{},'
        '"pagination":{"page":1,"page_size":10}}',
    )
    response = asyncio.run(events_controller.list_events(request, object()))

    assert response.status_code == 200
    assert "participation_records_count" in response.body.decode()
    assert observed["user_uuid"] == events_controller.MOCK_USER_ID


def test_event_details_passes_shared_mock_user_id(monkeypatch):
    observed = {}

    async def fake_get_event(database, event_uuid, user_uuid):
        observed["user_uuid"] = user_uuid
        return {"event_uuid": str(event_uuid), "is_saved": False}, []

    monkeypatch.setattr(
        events_controller.events_service,
        "get_event_details",
        fake_get_event,
    )
    response = asyncio.run(
        events_controller.get_event_details(uuid.uuid4(), object())
    )

    assert response.status_code == 200
    assert observed["user_uuid"] == events_controller.MOCK_USER_ID


def test_registration_uses_shared_mock_user_id(monkeypatch):
    observed = {}

    async def fake_register(database, event_uuid, user_uuid):
        observed["user_uuid"] = user_uuid
        return "created", event_uuid

    monkeypatch.setattr(events_controller.events_service, "register_event", fake_register)

    event_uuid = uuid.uuid4()
    request = _json_request(
        "POST",
        "/api/v1/events/registrations",
        '{"event_uuid":"' + str(event_uuid) + '"}',
    )
    response = asyncio.run(events_controller.register_event(request, object()))

    assert response.status_code == 201
    assert observed["user_uuid"] == events_controller.MOCK_USER_ID


def test_saved_event_uses_shared_mock_user_id(monkeypatch):
    observed = {}

    async def fake_update(database, event_uuid, user_uuid, is_saved):
        observed["user_uuid"] = user_uuid
        observed["is_saved"] = is_saved
        return is_saved, None

    monkeypatch.setattr(
        events_controller.events_service,
        "update_saved_event",
        fake_update,
    )

    request = _json_request(
        "PATCH",
        "/api/v1/events/saved",
        '{"event_uuid":"' + str(uuid.uuid4()) + '","user_id":"' +
        str(events_controller.MOCK_USER_ID) + '","is_saved":true}',
    )
    response = asyncio.run(events_controller.update_saved_event(request, object()))

    assert response.status_code == 200
    assert observed == {
        "user_uuid": events_controller.MOCK_USER_ID,
        "is_saved": True,
    }


def test_saved_event_mismatched_user_returns_forbidden():
    request = _json_request(
        "PATCH",
        "/api/v1/events/saved",
        '{"event_uuid":"' + str(uuid.uuid4()) + '","user_id":"' +
        str(uuid.uuid4()) + '","is_saved":true}',
    )
    response = asyncio.run(update_saved_event(request, object()))
    assert response.status_code == 403


def _json_request(method: str, path: str, body: str) -> Request:
    sent = False

    async def receive():
        nonlocal sent
        if sent:
            return {"type": "http.disconnect"}
        sent = True
        return {
            "type": "http.request",
            "body": body.encode(),
            "more_body": False,
        }

    return Request(
        {
            "type": "http",
            "http_version": "1.1",
            "method": method,
            "path": path,
            "headers": [(b"content-type", b"application/json")],
            "query_string": b"",
            "server": ("127.0.0.1", 8080),
            "client": ("127.0.0.1", 1234),
            "scheme": "http",
        },
        receive,
    )
