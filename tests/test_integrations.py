"""Auth/storage HTTP boundaries and optional PostgreSQL-specific integration tests."""

import asyncio
import json
from datetime import timedelta
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, select, text
from starlette.requests import Request

from config import Settings
from src.models.passport_model import FounderPassport
from src.models.upload_model import PreparedUpload
from src.service import auth_service
from src.service.storage_service import StorageService
from src.utils.api_errors import ApiError
from src.utils import helper_utils
from tests.test_profiles import submission


def auth_request(authorization):
    return Request(
        {
            "type": "http",
            "headers": [(b"authorization", authorization.encode("ascii"))],
        }
    )


def use_test_jwt_settings(monkeypatch):
    settings = Settings(_env_file=None, jwt_secret_key="test-secret-key-" * 3)
    monkeypatch.setattr(auth_service, "get_settings", lambda: settings)
    monkeypatch.setattr(helper_utils, "get_settings", lambda: settings)


async def test_auth_rejects_invalid_or_refresh_tokens(monkeypatch):
    use_test_jwt_settings(monkeypatch)
    refresh_token = helper_utils.get_jwt(
        {"user_id": str(uuid4())},
        timedelta(minutes=5),
        "refresh",
    )
    for token in ("not-a-jwt", refresh_token):
        with pytest.raises(ApiError) as error:
            await auth_service.get_current_user(auth_request(f"Bearer {token}"))
        assert error.value.status == 401


async def test_auth_extracts_user_id_from_valid_access_token(monkeypatch):
    use_test_jwt_settings(monkeypatch)
    user_id = uuid4()
    token = helper_utils.get_jwt(
        {"user_id": str(user_id)},
        timedelta(minutes=5),
        "access",
    )
    assert await auth_service.get_current_user(auth_request(f"Bearer {token}")) == user_id


async def test_storage_bucket_separation_and_compensation(monkeypatch):
    settings = Settings(
        _env_file=None, supabase_url="https://storage.example.org", supabase_secret_key="sb_secret_test"
    )
    requests = []
    client_type = httpx.AsyncClient

    def handler(request):
        requests.append(request)
        assert request.headers["apikey"] == "sb_secret_test"
        assert "authorization" not in request.headers
        return httpx.Response(200, json={})

    monkeypatch.setattr(
        httpx, "AsyncClient", lambda **kwargs: client_type(transport=httpx.MockTransport(handler))
    )
    service = StorageService(settings)
    private_reference = await service.upload(
        PreparedUpload(b"%PDF-test", "application/pdf", "owner/evidence.pdf", True)
    )
    public_url = await service.upload(
        PreparedUpload(b"\xff\xd8\xff", "image/jpeg", "owner/avatar.jpg", False)
    )
    assert private_reference == "owner/evidence.pdf"
    assert public_url == "https://storage.example.org/storage/v1/object/public/profile-media/owner/avatar.jpg"
    assert requests[0].url.path == "/storage/v1/object/passport-evidence/owner/evidence.pdf"
    await service.rollback_uploads()
    assert len([request for request in requests if request.method == "DELETE"]) == 2


async def test_concurrent_first_time_submissions(client, sessions):
    if sessions.kw["bind"].dialect.name != "postgresql":
        pytest.skip("Requires LABX_TEST_DATABASE_URL for PostgreSQL row/advisory locks")
    request_parts = submission()
    responses = await asyncio.gather(
        *[client.post("/api/v1/founder-passport", files=request_parts) for _ in range(2)]
    )
    assert sorted(response.status_code for response in responses) == [202, 202]
    async with sessions() as session:
        assert len((await session.scalars(select(FounderPassport))).all()) == 1


async def test_profile_revision_keeps_original_er_tables_unchanged(sessions):
    engine = sessions.kw["bind"]
    config = Config(str(Path(__file__).parents[1] / "alembic.ini"))

    def migrate(connection):
        original_tables = set(inspect(connection).get_table_names())
        assert "user_profiles" not in original_tables
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
        assert set(inspect(connection).get_table_names()) == original_tables | {"alembic_version"}
        assert connection.scalar(text("SELECT COUNT(*) FROM users")) == 1
        command.downgrade(config, "base")
        assert "user_profiles" not in inspect(connection).get_table_names()
        assert connection.scalar(text("SELECT COUNT(*) FROM users")) == 1

    async with engine.begin() as connection:
        await connection.run_sync(migrate)


async def test_profile_revision_preserves_a_preexisting_extension(sessions):
    engine = sessions.kw["bind"]
    config = Config(str(Path(__file__).parents[1] / "alembic.ini"))

    def migrate(connection):
        connection.execute(text("CREATE TABLE user_profiles (note TEXT)"))
        connection.execute(text("INSERT INTO user_profiles VALUES ('existing data')"))
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
        command.downgrade(config, "base")
        assert connection.scalar(text("SELECT note FROM user_profiles")) == "existing data"

    async with engine.begin() as connection:
        await connection.run_sync(migrate)


async def test_private_evidence_signing_contract_and_owner_scope(monkeypatch):
    owner = uuid4()
    settings = Settings(
        _env_file=None, supabase_url="https://storage.example.org", supabase_secret_key="sb_secret_test"
    )
    client_type = httpx.AsyncClient
    calls = []

    def handler(request):
        calls.append(request)
        assert request.method == "POST"
        assert request.url.path == f"/storage/v1/object/sign/passport-evidence/{owner}/evidence.pdf"
        assert json.loads(request.content) == {"expiresIn": 300}
        assert request.headers["apikey"] == "sb_secret_test"
        return httpx.Response(
            200, json={"signedURL": f"/object/sign/passport-evidence/{owner}/evidence.pdf?token=test"}
        )

    monkeypatch.setattr(
        httpx, "AsyncClient", lambda **kwargs: client_type(transport=httpx.MockTransport(handler))
    )
    service = StorageService(settings)
    assert await service.signed_evidence_url(f"{owner}/evidence.pdf", owner) == (
        f"https://storage.example.org/storage/v1/object/sign/passport-evidence/{owner}/evidence.pdf?token=test"
    )
    for reference in (f"{uuid4()}/evidence.pdf", f"{owner}/../private", "https://attacker.example/file"):
        with pytest.raises(ApiError) as error:
            await service.signed_evidence_url(reference, owner)
        assert error.value.status == 409
    assert len(calls) == 1


@pytest.mark.parametrize(
    "status,payload",
    [
        (500, {"error": "private diagnostics"}),
        (200, {}),
        (200, {"signedURL": "https://attacker.example/"}),
        (200, []),
    ],
)
async def test_signing_failure_is_safe(monkeypatch, status, payload):
    settings = Settings(
        _env_file=None, supabase_url="https://storage.example.org", supabase_secret_key="sb_secret_test"
    )
    client_type = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kwargs: client_type(
            transport=httpx.MockTransport(lambda request: httpx.Response(status, json=payload)),
        ),
    )
    owner = uuid4()
    with pytest.raises(ApiError) as error:
        await StorageService(settings).signed_evidence_url(f"{owner}/file.pdf", owner)
    assert error.value.status == 503
    assert "private diagnostics" not in error.value.error
