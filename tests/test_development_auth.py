"""No-token Postman workflow and explicit development-mode boundaries."""

from uuid import uuid4

import httpx
import pytest
from pydantic import ValidationError

from config import Settings, get_settings
from main import app
from src.service.auth_service import get_current_user
from tests.test_profiles import application, parts


def enable_local_identity(monkeypatch, user_id, email):
    """Exercise the real identity dependency without contacting Supabase."""
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("AUTH_ENABLED", "false")
    monkeypatch.setenv("DEV_USER_ID", str(user_id))
    monkeypatch.setenv("DEV_USER_EMAIL", email)
    get_settings.cache_clear()
    app.dependency_overrides.pop(get_current_user)

    def no_remote_auth(*args, **kwargs):
        raise AssertionError("No-auth requests must not contact Supabase Auth")

    monkeypatch.setattr(httpx, "AsyncClient", no_remote_auth)


async def test_no_token_create_read_draft_and_submit(client, monkeypatch):
    user_id = uuid4()
    enable_local_identity(monkeypatch, user_id, "developer@example.org")
    assert (await client.get("/api/v1/profiles")).status_code == 404
    response = await client.put(
        "/api/v1/profiles",
        files=parts(profile={"display_name": "Local Developer", "user_name": "local.developer"}),
    )
    assert response.status_code == 200, response.text
    details = response.json()["data"]["profile"]["profile_details"]
    assert details["user_uuid"] == str(user_id)
    assert details["email"] == "developer@example.org"

    response = await client.get("/api/v1/profiles")
    assert response.status_code == 200
    assert response.json()["data"]["profile"]["profile_type"] == "current_user"

    response = await client.put(
        "/api/v1/profiles",
        files=parts(founder_passport={"draft_details": application()}),
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"]["founder_passport"]["passport_status"] == "DRAFT"

    response = await client.post(
        "/api/v1/founder-passport",
        files=parts(passport_details={}, submission_details={"applicant_confirmation": True}),
    )
    assert response.status_code == 202, response.text
    assert response.json()["data"]["passport_status"] == "SUBMITTED"


async def test_existing_local_founder_and_external_redaction(client, identity, related, monkeypatch):
    enable_local_identity(monkeypatch, identity.id, identity.email)
    response = await client.get("/api/v1/profiles", headers={"Authorization": "Bearer ignored-in-dev"})
    assert response.status_code == 200, response.text
    assert response.json()["data"]["profile"]["profile_details"]["user_uuid"] == str(identity.id)

    response = await client.get("/api/v1/profiles", params={"profile_id": str(related["other"])})
    assert response.status_code == 200
    profile = response.json()["data"]["profile"]
    assert profile["profile_type"] == "external_user"
    assert profile["profile_details"]["email"] is None
    assert profile["overview"]["projects"] == []


async def test_swagger_does_not_require_token_in_local_mode(client, identity, monkeypatch):
    enable_local_identity(monkeypatch, identity.id, identity.email)
    response = await client.get("/openapi.json")
    assert response.status_code == 200
    schema = response.json()
    assert "securitySchemes" not in schema["components"]
    for path in ("/api/v1/profiles", "/api/v1/founder-passport"):
        for operation in schema["paths"][path].values():
            assert "security" not in operation


def test_authentication_is_enabled_by_default():
    assert Settings(_env_file=None).auth_enabled is True


@pytest.mark.parametrize("app_env", ["production", "staging"])
def test_no_auth_cannot_be_enabled_outside_development(app_env):
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            app_env=app_env,
            auth_enabled=False,
            dev_user_id=uuid4(),
            dev_user_email="developer@example.org",
        )


@pytest.mark.parametrize(
    "identity", [{}, {"dev_user_id": uuid4()}, {"dev_user_email": "developer@example.org"}]
)
def test_no_auth_requires_explicit_identity(identity):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, app_env="development", auth_enabled=False, **identity)
