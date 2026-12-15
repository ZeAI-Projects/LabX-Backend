"""Verify the disposable Postman server uses real rules without the application database."""

import httpx
import pytest

from database import database
from scripts.run_profile_test_server import SAMPLE_USERS, create_test_app


@pytest.fixture(autouse=True)
def forbid_application_database(monkeypatch):
    """Fail if any fixture-server request tries to acquire a real database session."""

    def forbidden():
        raise AssertionError("The disposable server must not use the configured database")

    monkeypatch.setattr(database, "session_factory", forbidden)


async def test_sample_profiles_and_disabled_write_routes():
    app = create_test_app()
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get("/api/v1/profiles")
            assert response.status_code == 200
            assert response.json()["data"]["profileType"] == "SELF"
            assert response.json()["data"]["profile_details"]["user_uuid"] == str(
                SAMPLE_USERS["founder"]["id"]
            )
            for account in ("inactive", "mentor"):
                response = await client.get(
                    "/api/v1/profiles", params={"profile_id": str(SAMPLE_USERS[account]["id"])}
                )
                assert response.status_code == 403
                assert response.json()["error"] == "An active founder account is required."
            assert (await client.put("/api/v1/profiles", json={"profile": {}})).status_code == 405
            assert (await client.get("/api/v1/founder-passport")).status_code == 404


@pytest.mark.parametrize("caller", ["inactive", "mentor"])
async def test_restricted_sample_caller_returns_403(caller):
    app = create_test_app(caller)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get("/api/v1/profiles")
            assert response.status_code == 403
            assert response.json()["error"] == "An active founder account is required."


async def test_missing_lifespan_does_not_fall_back_to_real_database():
    app = create_test_app()
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        assert (await client.get("/api/v1/profiles")).status_code == 500
