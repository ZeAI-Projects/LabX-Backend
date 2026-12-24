"""Isolated fixtures: never connect to the configured application database."""

import os
from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from config import get_settings
from database import base, get_db_session
from main import app
from src.models.profile_model import (
    Achievement,
    User,
    UserAchievement,
)
from src.models.roadmap_model import Domain, MissionSubmission, Roadmap
from src.service.auth_service import get_current_user
from src.service.storage_service import StorageService


@pytest.fixture(autouse=True)
def isolate_auth_settings(monkeypatch):
    """Keep local auth/schema choices out of the default ER-backed tests."""
    monkeypatch.setenv("AUTH_ENABLED", "true")
    monkeypatch.setenv("FILTER_EVENT_SCHEMA", "er113")
    get_settings.cache_clear()
    app.openapi_schema = None
    yield
    get_settings.cache_clear()
    app.openapi_schema = None


@pytest.fixture
def identity():
    """Provide a verified identity, independent of any real auth account."""
    return SimpleNamespace(id=uuid4(), email="founder@example.org")


@pytest_asyncio.fixture
async def sessions(identity):
    """Create a fresh in-memory database containing the mapped ER projections."""
    url = os.getenv("LABX_TEST_DATABASE_URL", "sqlite+aiosqlite://")
    schema = None
    admin_engine = None
    if url.startswith("postgresql"):
        if not (make_url(url).database or "").startswith("labx_test_"):
            raise RuntimeError("PostgreSQL tests require a dedicated database named labx_test_*")
        schema = "profile_test_" + uuid4().hex
        admin_engine = create_async_engine(url)
        async with admin_engine.begin() as connection:
            await connection.execute(text(f'CREATE SCHEMA "{schema}"'))
        engine = create_async_engine(url, connect_args={"server_settings": {"search_path": schema}})
    else:
        engine = create_async_engine(url)
    async with engine.begin() as connection:
        await connection.run_sync(base.metadata.create_all)
        if schema:
            # The real ER uses native enums, whose names may differ between installations.
            await connection.execute(
                text("CREATE TYPE existing_user_role AS ENUM ('FOUNDER','MENTOR','INVESTOR')")
            )
            await connection.execute(
                text(
                    "ALTER TABLE users ALTER COLUMN role TYPE existing_user_role USING role::existing_user_role"
                )
            )
            await connection.execute(
                text(
                    "CREATE TYPE existing_passport_status AS ENUM ('DRAFT','PENDING','APPROVED','REJECTED','REVOKED')"
                )
            )
            await connection.execute(
                text(
                    "ALTER TABLE founder_passports ALTER COLUMN application_status TYPE existing_passport_status USING application_status::existing_passport_status"
                )
            )
            await connection.execute(
                text("CREATE TYPE existing_verification_status AS ENUM ('PENDING','APPROVED','REJECTED')")
            )
            await connection.execute(
                text(
                    "ALTER TABLE users ALTER COLUMN verification_status TYPE existing_verification_status USING verification_status::existing_verification_status"
                )
            )
            await connection.execute(
                text(
                    "ALTER TABLE mission_submissions ALTER COLUMN ai_assessment_status TYPE existing_verification_status USING ai_assessment_status::existing_verification_status"
                )
            )
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory.begin() as session:
        session.add(
            User(
                id=identity.id,
                name="Alex Morgan",
                username="alex",
                email=identity.email,
                is_verified=True,
            )
        )
    yield factory
    await engine.dispose()
    if admin_engine:
        async with admin_engine.begin() as connection:
            await connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        await admin_engine.dispose()


@pytest_asyncio.fixture
async def related(sessions, identity):
    """Seed an owner roadmap, another founder's roadmap and real achievement records."""
    other, domain, roadmap, other_roadmap, achievement = (uuid4() for _ in range(5))
    async with sessions.begin() as session:
        session.add(User(id=other, name="Other Founder", username="other", email="other@example.org"))
        session.add(Domain(id=domain, domain_name="Climate Tech", display_order=1))
        await session.flush()
        session.add_all(
            [
                Roadmap(
                    id=roadmap,
                    user_id=identity.id,
                    domain_id=domain,
                    roadmap_name="GreenLoop",
                    roadmap_description="Circular marketplace",
                ),
                Roadmap(id=other_roadmap, user_id=other, domain_id=domain, roadmap_name="Private project"),
                Achievement(id=achievement, achievement_name="First Steps", description="First milestone"),
            ]
        )
        # These projections have no ORM relationships; persist parents before children.
        await session.flush()
        session.add(MissionSubmission(
            id=uuid4(),
            roadmap_id=roadmap,
            mission_id=uuid4(),
            user_id=identity.id,
            ai_assessment_status="APPROVED",
        ))
        session.add(UserAchievement(user_id=identity.id, achievement_id=achievement))
    return {"other": other, "roadmap": roadmap, "other_roadmap": other_roadmap}


@pytest.fixture
def storage(monkeypatch):
    """Store uploads in memory and capture compensating deletes."""
    objects = {}
    rolled_back = []

    async def upload(service, file):
        objects[file.object_path] = file.content
        service.uploaded.append(("test", file.object_path))
        return file.object_path if file.evidence else f"https://example.org/media/{file.object_path}"

    async def rollback(service):
        for _, path in service.uploaded:
            objects.pop(path, None)
            rolled_back.append(path)

    async def signed_url(service, reference, owner):
        assert reference.startswith(str(owner) + "/")
        return "https://example.org/private/" + reference + "?token=test"

    monkeypatch.setattr(StorageService, "signed_evidence_url", signed_url)
    monkeypatch.setattr(StorageService, "upload", upload)
    monkeypatch.setattr(StorageService, "rollback_uploads", rollback)
    return objects, rolled_back


@pytest_asyncio.fixture
async def client(sessions, identity, storage):
    """Exercise real routes and database queries with only auth/storage substituted."""

    async def database():
        async with sessions() as session:
            yield session

    app.dependency_overrides[get_db_session] = database
    app.dependency_overrides[get_current_user] = lambda: identity.id
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()
