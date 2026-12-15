"""Filter HTTP boundary using the shared identity, session, and request context."""

import logging
from collections.abc import Callable, Coroutine
from typing import Annotated, Any

from fastapi import Depends, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db_session
from src.models.common_schemas import ErrorDetail, ErrorInfo, GeneralErrorResponse
from src.models.filter_schemas import FilterQuery, FilterResponse
from src.service import filter_service
from src.service.auth_service import AuthenticatedUser, get_current_user
from src.utils.api_errors import ApiError

logger = logging.getLogger(__name__)


def _error(
    request: Request, status: int, code: str, message: str,
    details: list[ErrorDetail] | None = None,
) -> JSONResponse:
    """Return the contract's structured error without echoing private input."""
    payload = GeneralErrorResponse(
        request_id=request.state.request_id, message=message,
        error=ErrorInfo(code=code, details=details or []),
    )
    return JSONResponse(
        status_code=status, content=payload.model_dump(mode="json"),
        headers={"WWW-Authenticate": "Bearer"} if status == 401 else None,
    )


class FilterRoute(APIRoute):
    """Translate failures to the filter contract's 400/401/500 responses."""

    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        """Wrap dependency and controller failures without changing other routes."""
        handler = super().get_route_handler()

        async def handle(request: Request) -> Response:
            """Reject repeated scalar parameters and sanitize unexpected failures."""
            try:
                for field in FilterQuery.model_fields:
                    if field != "domain" and len(request.query_params.getlist(field)) > 1:
                        raise filter_service.InvalidFilterQuery(field, "Supply this parameter only once.")
                return await handler(request)
            except RequestValidationError as exc:
                details = [
                    ErrorDetail(field=".".join(str(part) for part in issue["loc"][1:]), reason=issue["msg"])
                    for issue in exc.errors()
                ]
                return _error(request, 400, "INVALID_QUERY_PARAMETER", "Invalid request.", details)
            except filter_service.InvalidFilterQuery as exc:
                return _error(request, 400, "INVALID_QUERY_PARAMETER", "Invalid request.", [
                    ErrorDetail(field=exc.field, reason=exc.reason),
                ])
            except filter_service.FounderNotFound:
                return _error(request, 401, "UNAUTHORIZED", "A valid founder access token is required.")
            except Exception as exc:
                if isinstance(exc, ApiError) and exc.status in (401, 403):
                    return _error(request, 401, "UNAUTHORIZED", "A valid founder access token is required.")
                logger.error("Filter request %s failed (%s)", request.state.request_id, type(exc).__name__)
                return _error(request, 500, "INTERNAL_SERVER_ERROR", "Unable to retrieve filter options.")

        return handle


async def get_filter_options(
    request: Request,
    query: Annotated[FilterQuery, Query()],
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    database: Annotated[AsyncSession, Depends(get_db_session)],
) -> FilterResponse:
    """Return selectable choices for the verified founder."""
    result = await filter_service.get_filter_options(database, user.id, query)
    return FilterResponse(request_id=request.state.request_id, data=result)
