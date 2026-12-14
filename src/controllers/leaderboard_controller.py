"""Leaderboard HTTP boundary using the shared identity, session and request context."""

import logging
from collections.abc import Callable, Coroutine
from typing import Annotated, Any

from fastapi import Depends, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db_session
from src.models.leaderboard_schemas import (
    ErrorDetail,
    ErrorInfo,
    LeaderboardError,
    LeaderboardQuery,
    LeaderboardResponse,
)
from src.service import leaderboard_service
from src.service.auth_service import AuthenticatedUser, get_current_user
from src.utils.api_errors import ApiError

logger = logging.getLogger(__name__)


def _error(
    request: Request, status: int, code: str, message: str,
    details: list[ErrorDetail] | None = None,
) -> JSONResponse:
    """The leaderboard contract uses a string status and structured error object."""
    payload = LeaderboardError(
        request_id=request.state.request_id,
        message=message,
        error=ErrorInfo(code=code, details=details or []),
    )
    return JSONResponse(
        status_code=status,
        content=payload.model_dump(mode="json"),
        headers={"WWW-Authenticate": "Bearer"} if status == 401 else None,
    )


def _bad_request(request: Request, details: list[ErrorDetail]) -> JSONResponse:
    return _error(request, 400, "INVALID_QUERY_PARAMETER", "Invalid request.", details)


def _unauthorized(request: Request) -> JSONResponse:
    return _error(request, 401, "UNAUTHORIZED", "A valid founder access token is required.")


def _server_error(request: Request, exc: Exception) -> JSONResponse:
    # Log only the type and trace ID, never SQL parameters or upstream payloads.
    logger.error("Leaderboard request %s failed (%s)", request.state.request_id, type(exc).__name__)
    return _error(request, 500, "INTERNAL_SERVER_ERROR", "Unable to retrieve leaderboard.")


class LeaderboardRoute(APIRoute):
    """Apply leaderboard's 400/401/500 contract without changing other feature errors."""

    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handler = super().get_route_handler()

        async def handle(request: Request) -> Response:
            try:
                repeated = [
                    ErrorDetail(field=key, reason="Supply this parameter only once.")
                    for key in LeaderboardQuery.model_fields
                    if key != "domain" and len(request.query_params.getlist(key)) > 1
                ]
                if repeated:
                    return _bad_request(request, repeated)
                return await handler(request)
            except RequestValidationError as exc:
                return _bad_request(request, [
                    ErrorDetail(field=str(issue["loc"][1]), reason=issue["msg"])
                    for issue in exc.errors()
                ])
            except leaderboard_service.InvalidDomain:
                return _bad_request(request, [
                    ErrorDetail(field="domain", reason="Select only eligible roadmap domains.")
                ])
            except leaderboard_service.FounderNotFound:
                return _unauthorized(request)
            except ApiError as exc:
                if exc.status in (401, 403):
                    return _unauthorized(request)
                return _server_error(request, exc)
            except Exception as exc:
                return _server_error(request, exc)

        return handle


async def get_leaderboard(
    request: Request,
    query: Annotated[LeaderboardQuery, Query()],
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    database: Annotated[AsyncSession, Depends(get_db_session)],
) -> LeaderboardResponse:
    """Return rankings and, only for an unfiltered request, overview KPIs."""
    result = await leaderboard_service.get_leaderboard(database, user.id, query)
    return LeaderboardResponse(request_id=request.state.request_id, data=result)
