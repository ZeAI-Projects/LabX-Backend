"""Run the real GET Profile handler against disposable accounts for Postman.

Start from the repository directory:
    python -m scripts.run_profile_test_server

This server binds only to loopback and never uses DATABASE_URL. It exposes only
GET Profile and documentation. All sample data disappears when it stops.
"""

import argparse
from contextlib import asynccontextmanager
from uuid import UUID

import uvicorn
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from starlette.exceptions import HTTPException

from database import base, get_db_session
from src.application import request_context
from src.controllers.profiles_controller import get_profile
from src.models.common_schemas import ApiResponse, ErrorResponse
from src.models.profile_model import User
from src.models.profile_schemas import ProfileReadData
from src.service.auth_service import AuthenticatedUser, get_current_user
from src.utils.api_errors import ApiError, api_error_handler, http_error_handler, validation_error_handler

SAMPLE_USERS = {
    "founder": {
        "id": UUID("10000000-0000-4000-8000-000000000001"),
        "name": "Active Test Founder",
        "username": "test_founder",
        "email": "founder@example.org",
        "role": "FOUNDER",
        "is_active": True,
    },
    "inactive": {
        "id": UUID("10000000-0000-4000-8000-000000000002"),
        "name": "Inactive Test Founder",
        "username": "test_inactive",
        "email": "inactive@example.org",
        "role": "FOUNDER",
        "is_active": False,
    },
    "mentor": {
        "id": UUID("10000000-0000-4000-8000-000000000003"),
        "name": "Test Mentor",
        "username": "test_mentor",
        "email": "mentor@example.org",
        "role": "MENTOR",
        "is_active": True,
    },
}


def create_test_app(caller: str = "founder") -> FastAPI:
    """Use the real controller/service/repository with an isolated SQLite session."""
    sample = SAMPLE_USERS[caller]

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        """Create and dispose of an in-memory database for this process only."""
        engine = create_async_engine("sqlite+aiosqlite://")
        try:
            async with engine.begin() as connection:
                await connection.run_sync(base.metadata.create_all)
            sessions = async_sessionmaker(engine, expire_on_commit=False)
            async with sessions.begin() as session:
                session.add_all(User(**values) for values in SAMPLE_USERS.values())
            app.state.test_sessions = sessions
            yield
        finally:
            if hasattr(app.state, "test_sessions"):
                del app.state.test_sessions
            await engine.dispose()

    app = FastAPI(
        title="LabX GET Profile - Disposable Postman Test Server",
        description=f"In-memory sample accounts only. Caller: {caller}. No token required. "
        "This server does not use the configured application database or Supabase Auth.",
        lifespan=lifespan,
    )

    async def test_database():
        """Never fall back to the configured database, including outside the lifespan."""
        async with app.state.test_sessions() as session:
            yield session

    async def test_identity():
        """Choose the caller at process startup, without any client-controlled role override."""
        return AuthenticatedUser(sample["id"], sample["email"], True)

    app.dependency_overrides[get_db_session] = test_database
    app.dependency_overrides[get_current_user] = test_identity
    app.add_exception_handler(ApiError, api_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.add_exception_handler(HTTPException, http_error_handler)
    app.middleware("http")(request_context)
    app.add_api_route(
        "/api/v1/profiles",
        get_profile,
        methods=["GET"],
        response_model=ApiResponse[ProfileReadData],
        responses={status: {"model": ErrorResponse} for status in (400, 403, 404, 422, 500)},
        openapi_extra={"security": []},
    )
    return app


def main() -> None:
    """Keep the disposable server separate from the normal app on port 8080."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--caller", choices=tuple(SAMPLE_USERS), default="founder")
    parser.add_argument("--port", type=int, default=8081)
    args = parser.parse_args()
    uvicorn.run(create_test_app(args.caller), host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
