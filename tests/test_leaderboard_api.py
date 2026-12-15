"""HTTP contract checks. These tests never connect to Supabase or the real database."""

import asyncio
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock
from uuid import UUID

import httpx
import pytest
import yaml
from jsonschema import Draft4Validator, FormatChecker

from database.database import get_db_session
from main import app
from src.repository import leaderboard_repository as repo
from src.service import auth_service as auth

VIEWER = UUID(int=1)
ALEX = UUID(int=2)
TECH = UUID(int=30)
ART = UUID(int=31)
CLIENT = httpx.AsyncClient


def _json_schema(value: Any) -> Any:
    """Translate OpenAPI 3.0 nullable into JSON Schema for response validation."""
    if isinstance(value, list):
        return [_json_schema(item) for item in value]
    if not isinstance(value, dict):
        return value
    result = {key: _json_schema(item) for key, item in value.items()}
    if result.pop("nullable", False):
        result["type"] = [result["type"], "null"]
    return result


CONTRACT = _json_schema(
    yaml.safe_load(
        (Path(__file__).parents[1] / "openapi (3).yaml").read_text(encoding="utf-8")
    )
)


def validate_response(response: httpx.Response) -> None:
    """Check actual HTTP JSON against the supplied YAML, including UUID/date formats."""
    responses = CONTRACT["paths"]["/leaderboard"]["get"]["responses"]
    definition = responses[str(response.status_code)]
    if "$ref" in definition:
        definition = CONTRACT["components"]["responses"][
            definition["$ref"].split("/")[-1]
        ]
    schema = {
        **definition["content"]["application/json"]["schema"],
        "components": CONTRACT["components"],
    }
    Draft4Validator(schema, format_checker=FormatChecker()).validate(response.json())
    expected = {"status", "message", "request_id", "timestamp"}
    expected.add("data" if response.status_code == 200 else "error")
    assert set(response.json()) == expected


def get(query: str = "", header: str = "Bearer test-token") -> httpx.Response:
    """Send one in-process request with no network access."""

    async def request() -> httpx.Response:
        """Create a fresh ASGI client in the current event loop."""
        async with CLIENT(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            return await client.get(
                "/api/v1/leaderboard" + query, headers={"Authorization": header}
            )

    response = asyncio.run(request())
    validate_response(response)
    payload = response.json()
    assert UUID(payload["request_id"])
    assert response.headers["x-request-id"] == payload["request_id"]
    assert response.headers["cache-control"] == "no-store"
    assert datetime.fromisoformat(payload["timestamp"]).utcoffset() == timedelta(0)
    assert payload["status"] == ("success" if response.status_code == 200 else "error")
    return response


@pytest.fixture(autouse=True)
def isolate(monkeypatch: pytest.MonkeyPatch) -> None:
    """Mock only the external identity provider and data access layer."""

    def verify(request: httpx.Request) -> httpx.Response:
        """Require a real verification call with both expected headers."""
        assert request.url == "https://project.example/auth/v1/user"
        assert request.headers["apikey"] == "test-key"
        if request.headers["Authorization"] == "Bearer test-token":
            return httpx.Response(200, json={"id": str(VIEWER)})
        if request.headers["Authorization"] == "Bearer unavailable":
            return httpx.Response(503)
        if request.headers["Authorization"] == "Bearer anonymous":
            return httpx.Response(200, json={"id": str(VIEWER), "is_anonymous": True})
        return httpx.Response(401)

    settings = SimpleNamespace(
        supabase_url="https://project.example/", supabase_publishable_key="test-key",
        auth_enabled=True, http_timeout_seconds=5.0
    )
    monkeypatch.setattr(auth, "get_settings", lambda: settings)
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kw: CLIENT(transport=httpx.MockTransport(verify), **kw),
    )
    monkeypatch.setitem(app.dependency_overrides, get_db_session, lambda: None)
    monkeypatch.setattr(
        repo, "get_viewer", AsyncMock(return_value=repo.Viewer(20, [TECH, ART]))
    )
    rows = [
        repo.Candidate(ALEX, "Alex", "@alex", 100, 1, "Tech", "Grow", "Level 3"),
        repo.Candidate(VIEWER, "Maya", "@maya", 20, 2, None, None, None),
    ]
    monkeypatch.setattr(repo, "get_candidates", AsyncMock(return_value=rows))
    monkeypatch.setattr(
        repo, "get_activity", AsyncMock(return_value={VIEWER: repo.Activity(2, 3)})
    )


@pytest.mark.parametrize(
    "query", ["", "?search=%20%20", "?leaderboard_scope=global&type=labx"]
)
def test_points_overview(query: str) -> None:
    """The signed-in user is pinned by identity and null roadmap fields are present."""
    response = get(query)
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["kpi"] == {
        "ranked_founders": 2,
        "current_rank": 2,
        "leading_labx_score": 100,
        "your_labx_points": 20,
    }
    assert data["rankings"]["total_items"] == 2
    assert data["rankings"]["items"][1] == {
        "rank": 2,
        "global_rank": 2,
        "is_current_user": True,
        "points": 20,
        "domain": None,
        "stage": None,
        "level": None,
        "founder": {"id": str(VIEWER), "name": "Maya", "username": "@maya"},
    }
    repo.get_activity.assert_not_awaited()
    repo.get_viewer.assert_awaited_once_with(None, VIEWER)


@pytest.mark.parametrize("scope", ["global", "domain"])
def test_pulse_order_and_metrics(scope: str) -> None:
    """The top Pulse founder can have fewer points than the leading LabX score."""
    data = get(f"?leaderboard_scope={scope}&type=labx_pulse").json()["data"]
    first, second = data["rankings"]["items"]
    assert (first["rank"], first["global_rank"], first["points"]) == (1, 2, 20)
    assert (first["current_streak_days"], first["completed_missions"]) == (2, 3)
    assert (second["current_streak_days"], second["completed_missions"]) == (0, 0)
    assert data["kpi"]["current_rank"] == 1
    assert data["kpi"]["leading_labx_score"] == 100
    assert repo.get_candidates.await_args.args[2] == (
        [TECH, ART] if scope == "domain" else None
    )


def test_pulse_tie_and_equal_metric() -> None:
    """One equal metric and two opposing metrics tie, so name beats points."""
    repo.get_candidates.return_value = [
        repo.Candidate(ALEX, "Zoe", "@zoe", 100, 1, None, None, None),
        repo.Candidate(VIEWER, "Maya", "@maya", 20, 2, None, None, None),
    ]
    repo.get_activity.return_value = {
        VIEWER: repo.Activity(2, 3),
        ALEX: repo.Activity(2, 1),
    }
    data = get("?type=labx_pulse").json()["data"]
    assert data["rankings"]["items"][0]["founder"]["name"] == "Maya"


def test_multiselect_and_search() -> None:
    """A filtered Pulse result is re-ranked, preserves global rank and excludes KPI."""
    repo.get_candidates.return_value = [repo.get_candidates.return_value[1]]
    query = f"?type=labx_pulse&domain={TECH}&domain={ART}&stage=Build&level=2&search=%20Maya%20"
    data = get(query).json()["data"]
    assert set(data) == {"rankings"}
    (item,) = data["rankings"]["items"]
    assert (item["rank"], item["global_rank"]) == (1, 2)
    _, filters, domains = repo.get_candidates.await_args.args
    assert (domains, filters.stage, filters.level, filters.search) == (
        [TECH, ART],
        "Build",
        2,
        "Maya",
    )


@pytest.mark.parametrize(
    "query", ["?search=absent", f"?domain={TECH}", "?level=1", "?stage=Launch"]
)
def test_empty_filtered_result(query: str) -> None:
    """Each filter independently suppresses KPI, even with zero matches."""
    repo.get_candidates.return_value = []
    assert get(query).json()["data"] == {"rankings": {"items": [], "total_items": 0}}


@pytest.mark.parametrize(
    "query",
    [
        "?leaderboard_scope=local",
        "?scope=global",
        "?leaderboard_scope=",
        "?leaderboard_scope=global&leaderboard_scope=domain",
        "?user_id=" + str(ALEX),
        "?page=1",
        "?type=pulse",
        "?type=labx&type=labx_pulse",
        "?type=",
        "?stage=Unknown",
        "?stage=",
        "?stage=Build&stage=Grow",
        "?level=0",
        "?level=1.5",
        "?level=1.0",
        "?level=-1",
        "?level=true",
        "?level=",
        "?level=1&level=2",
        "?domain=invalid",
        "?domain=",
        f"?domain={TECH},{ART}",
        f"?domain={TECH}&domain={TECH}",
        f"?domain={UUID(int=32)}",
        "?search=" + "x" * 101,
        "?search=%00",
        "?search=first&search=second",
    ],
)
def test_invalid_filter(query: str) -> None:
    """Errors use the contract's field-level 400 envelope, not FastAPI's 422."""
    response = get(query)
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "INVALID_QUERY_PARAMETER"
    assert error["details"][0]["field"] == query[1:].split("=")[0]
    repo.get_candidates.assert_not_awaited()


@pytest.mark.parametrize(
    "header", ["", "Basic invalid", "Bearer invalid", "Bearer token with spaces", "Bearer anonymous"]
)
def test_invalid_authentication(header: str) -> None:
    """Credentials are verified before any database fetch."""
    response = get(header=header)
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    repo.get_viewer.assert_not_awaited()


def test_no_active_founder() -> None:
    """A valid token alone does not grant access to a missing or disabled founder."""
    repo.get_viewer.return_value = None
    assert get().status_code == 401
    repo.get_candidates.assert_not_awaited()


def test_safe_failures() -> None:
    """Provider and SQL errors do not expose internal credentials or database messages."""
    assert get(header="Bearer unavailable").status_code == 500
    repo.get_candidates.side_effect = RuntimeError("private connection details")
    response = get()
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_SERVER_ERROR"
    assert "private connection" not in response.text


def test_openapi() -> None:
    """The only operation on /api/v1/leaderboard is the specified authenticated GET."""
    operations = app.openapi()["paths"]["/api/v1/leaderboard"]
    assert "/leaderboard" not in app.openapi()["paths"]
    assert set(operations) == {"get"}
    operation = operations["get"]
    assert operation["operationId"] == "getLeaderboard"
    assert operation["security"] == [{"BearerAuth": []}]
    assert {p["name"] for p in operation["parameters"]} == {
        "leaderboard_scope",
        "type",
        "domain",
        "stage",
        "level",
        "search",
    }
    assert {"200", "400", "401", "500"} == operation["responses"].keys()
    assert "422" not in operation["responses"]


@pytest.mark.parametrize("scope", ["global", "domain"])
def test_labx_scope(scope: str) -> None:
    """Both LabX scopes fetch the appropriate population and include all KPIs."""
    response = get(f"?leaderboard_scope={scope}&type=labx")
    assert response.status_code == 200
    assert set(response.json()["data"]) == {"kpi", "rankings"}
    assert repo.get_candidates.await_args.args[2] == (
        [TECH, ART] if scope == "domain" else None
    )


@pytest.mark.parametrize("kind", ["labx", "labx_pulse"])
def test_no_eligible_domains(kind: str) -> None:
    """A caller with no assessed roadmaps has an empty domain overview."""
    repo.get_viewer.return_value = repo.Viewer(20, [])
    data = get(f"?leaderboard_scope=domain&type={kind}").json()["data"]
    assert data == {
        "rankings": {"items": [], "total_items": 0},
        "kpi": {
            "ranked_founders": 0,
            "current_rank": None,
            "leading_labx_score": 0,
            "your_labx_points": 20,
        },
    }
    repo.get_candidates.assert_not_awaited()
    repo.get_activity.assert_not_awaited()


def test_level_larger_than_database_range() -> None:
    """Positive levels outside the ER's SMALLINT range return no matches, not 500."""
    data = get("?level=9999999999999999999999").json()["data"]
    assert data == {"rankings": {"items": [], "total_items": 0}}
    repo.get_candidates.assert_not_awaited()


def test_zero_pulse_metrics_and_uuid_tie() -> None:
    """Constant zero metrics are safe; equal names use UUID as the final tie break."""
    repo.get_candidates.return_value = [
        repo.Candidate(ALEX, "Maya", "@alex", 0, 2, None, None, None),
        repo.Candidate(VIEWER, "maya", "@maya", 0, 1, None, None, None),
    ]
    repo.get_viewer.return_value = repo.Viewer(0, [TECH])
    repo.get_activity.return_value = {}
    data = get("?type=labx_pulse").json()["data"]
    assert [item["founder"]["id"] for item in data["rankings"]["items"]] == [
        str(VIEWER),
        str(ALEX),
    ]
    assert data["kpi"]["leading_labx_score"] == 0


def test_pulse_uses_exact_arithmetic() -> None:
    """The exact tie 1/10 + 2/10 == 3/10 must be decided by name."""
    low, high = UUID(int=3), UUID(int=4)
    repo.get_candidates.return_value = [
        repo.Candidate(high, "Maximum", "@max", 10, 1, None, None, None),
        repo.Candidate(VIEWER, "Aaron", "@maya", 3, 2, None, None, None),
        repo.Candidate(ALEX, "Zoe", "@alex", 1, 3, None, None, None),
        repo.Candidate(low, "Minimum", "@min", 0, 4, None, None, None),
    ]
    repo.get_activity.return_value = {
        high: repo.Activity(10, 0),
        ALEX: repo.Activity(2, 0),
    }
    items = get("?type=labx_pulse").json()["data"]["rankings"]["items"]
    assert [item["founder"]["name"] for item in items] == [
        "Maximum",
        "Aaron",
        "Zoe",
        "Minimum",
    ]


def test_unrelated_routes_keep_validation_behavior() -> None:
    """The custom leaderboard route does not replace other APIs' error handlers."""

    async def request() -> None:
        async with CLIENT(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            assert (await client.get("/health")).status_code == 200
            response = await client.get("/employee-details/not-a-uuid")
            assert response.status_code == 422
            assert response.json()["status"] == 422
            assert "error" in response.json()

    asyncio.run(request())


def test_local_mode_uses_shared_configured_founder(monkeypatch) -> None:
    """Leaderboard honors Profile's local identity and does not contact Supabase."""
    from config import get_settings

    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("AUTH_ENABLED", "false")
    monkeypatch.setenv("DEV_USER_ID", str(VIEWER))
    monkeypatch.setenv("DEV_USER_EMAIL", "founder@example.org")
    get_settings.cache_clear()
    monkeypatch.setattr(auth, "get_settings", get_settings)

    def unexpected_auth_call(**kwargs):
        raise AssertionError("Local mode must not call Supabase")

    monkeypatch.setattr(httpx, "AsyncClient", unexpected_auth_call)
    response = get(header="")
    assert response.status_code == 200
    repo.get_viewer.assert_awaited_once_with(None, VIEWER)
    assert response.json()["data"]["rankings"]["items"][1]["is_current_user"]
    app.openapi_schema = None
    assert "security" not in app.openapi()["paths"]["/api/v1/leaderboard"]["get"]
