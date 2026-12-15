
import logging
import traceback
from http import HTTPStatus
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import Response

from src.exceptions import (
    DashboardConnectivityError,
    DashboardForbiddenError,
    DashboardRepositoryError,
)
from src.routes.routes import router
from src.utils.helper_utils import send_dashboard_error_response
from database import dispose_database_engine
from config import get_settings


logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await dispose_database_engine()


app = FastAPI(lifespan=lifespan)
app.include_router(router)

_DASHBOARD_PATHS = {
    "/dashboard",
    "/api/v1/dashboard",
    "/api/v1/daily-quest",
}


def _safe_traceback_locations(exc: BaseException) -> str:
    """Return traceback locations without exception messages or source text."""
    locations = []
    seen: set[int] = set()
    current: BaseException | None = exc

    while current is not None and id(current) not in seen:
        seen.add(id(current))

        frames = traceback.extract_tb(current.__traceback__)

        frame_locations = " -> ".join(
            f"{frame.name}:{frame.lineno}" for frame in frames
        )

        if frame_locations:
            locations.append(
                f"{type(current).__name__}[{frame_locations}]"
            )

        current = current.__cause__ or current.__context__

    return " <- ".join(locations) or "unavailable"


def _log_dashboard_exception(
    request: Request,
    exc: BaseException,
) -> None:
    """Log a Dashboard exception without secrets or credential values."""
    logger.error(
        "Dashboard error for %s %s",
        request.method,
        request.url.path,
        exc_info=(type(exc), exc, exc.__traceback__)
        if get_settings().app_env.strip().lower() == "development"
        else None,
    )


@app.exception_handler(StarletteHTTPException)
async def handle_http_exception(
    request: Request,
    exc: StarletteHTTPException,
) -> Response:
    """Standardize Dashboard HTTP errors and delegate other paths to FastAPI."""

    if request.url.path not in _DASHBOARD_PATHS or exc.status_code < 400:
        if exc.status_code in (
            status.HTTP_204_NO_CONTENT,
            status.HTTP_304_NOT_MODIFIED,
        ):
            return Response(
                status_code=exc.status_code,
                headers=exc.headers,
            )

        return JSONResponse(
            {"detail": exc.detail},
            status_code=exc.status_code,
            headers=exc.headers,
        )

    headers = dict(exc.headers or {})

    if exc.status_code == status.HTTP_405_METHOD_NOT_ALLOWED:
        allow_header = next(
            (
                name for name in headers
                if name.lower() == "allow"
            ),
            "Allow",
        )

        headers[allow_header] = "GET"
        message = "Method Not Allowed"

        error = (
            f"{request.method} method is not supported for the Dashboard "
            "endpoint. Please use GET."
        )

    else:
        try:
            message = HTTPStatus(exc.status_code).phrase
        except ValueError:
            message = "Request Error"

        error = (
            exc.detail
            if isinstance(exc.detail, str)
            else "The request could not be completed."
        )

    return send_dashboard_error_response(
        exc.status_code,
        message,
        error,
        headers=headers or None,
    )


@app.exception_handler(RequestValidationError)
async def handle_request_validation_error(
    request: Request,
    exc: RequestValidationError,
) -> Response:
    """Return sanitized validation errors for Dashboard requests only."""

    if request.url.path not in _DASHBOARD_PATHS:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"detail": jsonable_encoder(exc.errors())},
        )

    return send_dashboard_error_response(
        HTTPStatus.UNPROCESSABLE_ENTITY,
        "Invalid request",
        "One or more request fields are invalid. "
        "Please check the request and try again.",
    )


@app.exception_handler(DashboardRepositoryError)
async def handle_dashboard_repository_error(
    request: Request,
    exc: DashboardRepositoryError,
) -> JSONResponse:
    """Return a sanitized response for Dashboard repository failures."""

    _log_dashboard_exception(request, exc)

    logger.error(
        "Dashboard repository failure for %s %s (traceback=%s)",
        request.method,
        request.url.path,
        _safe_traceback_locations(exc),
    )

    return send_dashboard_error_response(
        status.HTTP_500_INTERNAL_SERVER_ERROR,
        "Internal server error",
        "An unexpected server error occurred while retrieving dashboard details",
    )


@app.exception_handler(DashboardForbiddenError)
async def handle_dashboard_forbidden_error(
    request: Request,
    exc: DashboardForbiddenError,
) -> JSONResponse:
    return send_dashboard_error_response(
        status.HTTP_403_FORBIDDEN,
        "Forbidden",
        "The authenticated user is not a Founder.",
    )


@app.exception_handler(DashboardConnectivityError)
async def handle_dashboard_connectivity_error(
    request: Request,
    exc: DashboardConnectivityError,
) -> JSONResponse:
    _log_dashboard_exception(request, exc)
    return send_dashboard_error_response(
        status.HTTP_500_INTERNAL_SERVER_ERROR,
        "Internal server error",
        "An unexpected server error occurred while retrieving dashboard details",
    )


@app.exception_handler(Exception)
async def handle_unexpected_exception(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    """Handle unexpected Dashboard errors without changing unrelated API behavior."""

    if request.url.path not in _DASHBOARD_PATHS:
        raise exc

    _log_dashboard_exception(request, exc)

    logger.error(
        "Unexpected Dashboard error "
        "(type=%s, traceback=%s)",
        type(exc).__name__,
        _safe_traceback_locations(exc),
    )

    return send_dashboard_error_response(
        status.HTTP_500_INTERNAL_SERVER_ERROR,
        "Internal server error",
        "An unexpected server error occurred while retrieving dashboard details",
    )


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8080,
        reload=True,
    )
