"""Cross-feature regressions for centralized validation and error handling."""

from uuid import UUID

import httpx
import pytest

from config import get_settings
from database.database import get_db_session
from main import app, create_app
from src.service.auth_service import get_current_user


@pytest.mark.parametrize(
    "path,fields",
    [
        (
            "/api/v1/leaderboard?stage=Build&stage=Grow&type=labx&type=labx_pulse",
            ["type", "stage"],
        ),
        (
            "/api/v1/filter?leaderboard_scope=global&leaderboard_scope=domain&stage=Build&stage=Grow",
            ["leaderboard_scope"],
        ),
    ],
)
async def test_repeated_scalars_fail_before_authentication_or_database(client, monkeypatch, path, fields):
    """Preserve rejection order and each feature's multi-error behavior."""

    def unexpected_dependency():
        raise AssertionError("Repeated scalar parameters must fail before dependency access")

    monkeypatch.setitem(app.dependency_overrides, get_current_user, unexpected_dependency)
    monkeypatch.setitem(app.dependency_overrides, get_db_session, unexpected_dependency)
    response = await client.get(path)
    assert response.status_code == 400
    payload = response.json()
    assert payload["status"] == "error"
    assert payload["error"]["code"] == "INVALID_QUERY_PARAMETER"
    assert [detail["field"] for detail in payload["error"]["details"]] == fields
    assert UUID(payload["request_id"])
    assert response.headers["x-request-id"] == payload["request_id"]
    assert response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("path,field", [("leaderboard", "domain"), ("filter", "domain.0")])
async def test_invalid_list_element_keeps_feature_error_location(client, path, field):
    """A shared handler preserves the established field path for each API."""
    response = await client.get(f"/api/v1/{path}?domain=not-a-uuid")
    assert response.status_code == 400
    payload = response.json()
    assert payload["status"] == "error"
    assert payload["error"]["details"][0]["field"] == field


@pytest.mark.parametrize("path", ["leaderboard", "filter"])
async def test_unexpected_dependency_failure_keeps_cors_and_safe_error(identity, monkeypatch, path):
    """Browser clients must still be able to read sanitized infrastructure failures."""
    origin = "https://frontend.example.org"
    monkeypatch.setenv("FRONTEND_ORIGINS", origin)
    get_settings.cache_clear()
    application = create_app()

    def failed_database():
        raise RuntimeError("private connection details")

    application.dependency_overrides[get_db_session] = failed_database
    application.dependency_overrides[get_current_user] = lambda: identity
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=application), base_url="http://test"
    ) as client:
        response = await client.get(f"/api/v1/{path}", headers={"Origin": origin})
    assert response.status_code == 500
    assert response.headers["access-control-allow-origin"] == origin
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-request-id"] == response.json()["request_id"]
    assert response.json()["error"]["code"] == "INTERNAL_SERVER_ERROR"
    assert "private connection details" not in response.text
