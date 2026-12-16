import logging
import traceback
from http import HTTPStatus

from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import Response

from config import get_settings
from src.exceptions import (
    AchievementsRepositoryError,
    DailyQuestRepositoryError,
    DailyQuestValidationError,
    DashboardConnectivityError,
    DashboardForbiddenError,
    DashboardRepositoryError,
)
from src.utils.helper_utils import (
    send_api_error_response,
    send_response,
)

logger = logging.getLogger(__name__)

_DASHBOARD_PATHS = {
    "/dashboard",
    "/api/v1/dashboard",
}
_DAILY_QUEST_PATHS = {"/api/v1/daily-quest"}
_STANDARDIZED_PATHS = _DASHBOARD_PATHS | _DAILY_QUEST_PATHS
_ACHIEVEMENTS_PATHS = {"/achievements"}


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
            locations.append(f"{type(current).__name__}[{frame_locations}]")
        current = current.__cause__ or current.__context__

    return " <- ".join(locations) or "unavailable"


def _log_application_exception(request: Request, exc: BaseException) -> None:
    """Log an application failure without exposing it in the API response."""
    logger.error(
        "Application error for %s %s",
        request.method,
        request.url.path,
        exc_info=(type(exc), exc, exc.__traceback__)
        if get_settings().app_env.strip().lower() == "development"
        else None,
    )
    logger.error(
        "Application failure traceback (type=%s, locations=%s)",
        type(exc).__name__,
        _safe_traceback_locations(exc),
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Register centralized handlers while preserving module response contracts."""

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(
        request: Request,
        exc: StarletteHTTPException,
    ) -> Response:
        if request.url.path not in _STANDARDIZED_PATHS or exc.status_code < 400:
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
                (name for name in headers if name.lower() == "allow"),
                "Allow",
            )
            if request.url.path in _DAILY_QUEST_PATHS:
                allowed_methods = "GET, POST"
                supported_methods = "GET or POST"
                endpoint_name = "Daily Quest"
            else:
                allowed_methods = "GET"
                supported_methods = "GET"
                endpoint_name = "Dashboard"
            headers[allow_header] = allowed_methods
            message = "Method Not Allowed"
            error = (
                f"{request.method} method is not supported for the "
                f"{endpoint_name} endpoint. Please use {supported_methods}."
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

        return send_api_error_response(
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
        if request.url.path not in _STANDARDIZED_PATHS:
            return JSONResponse(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                content={"detail": jsonable_encoder(exc.errors())},
            )

        return send_api_error_response(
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
        _log_application_exception(request, exc)
        return send_api_error_response(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "Internal server error",
            "An unexpected server error occurred while retrieving dashboard details",
        )

    @app.exception_handler(DashboardForbiddenError)
    async def handle_dashboard_forbidden_error(
        request: Request,
        exc: DashboardForbiddenError,
    ) -> JSONResponse:
        return send_api_error_response(
            status.HTTP_403_FORBIDDEN,
            "Forbidden",
            "The authenticated user is not a Founder.",
        )

    @app.exception_handler(DashboardConnectivityError)
    async def handle_dashboard_connectivity_error(
        request: Request,
        exc: DashboardConnectivityError,
    ) -> JSONResponse:
        _log_application_exception(request, exc)
        return send_api_error_response(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "Internal server error",
            "An unexpected server error occurred while retrieving dashboard details",
        )

    @app.exception_handler(DailyQuestValidationError)
    async def handle_daily_quest_validation_error(
        request: Request,
        exc: DailyQuestValidationError,
    ) -> JSONResponse:
        return send_api_error_response(
            status.HTTP_400_BAD_REQUEST,
            "Bad Request",
            str(exc),
        )

    @app.exception_handler(DailyQuestRepositoryError)
    async def handle_daily_quest_repository_error(
        request: Request,
        exc: DailyQuestRepositoryError,
    ) -> JSONResponse:
        _log_application_exception(request, exc)
        return send_api_error_response(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "Internal server error",
            "An unexpected server error occurred while processing the Daily Quest request",
        )

    @app.exception_handler(AchievementsRepositoryError)
    async def handle_achievements_repository_error(
        request: Request,
        exc: AchievementsRepositoryError,
    ) -> JSONResponse:
        _log_application_exception(request, exc)
        return send_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            status_message="Failed to fetch achievements",
            data=None,
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_exception(
        request: Request,
        exc: Exception,
    ) -> JSONResponse:
        if request.url.path in _ACHIEVEMENTS_PATHS:
            _log_application_exception(request, exc)
            return send_response(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                status_message="Failed to fetch achievements",
                data=None,
            )
        if request.url.path not in _STANDARDIZED_PATHS:
            raise exc

        _log_application_exception(request, exc)
        error = (
            "An unexpected server error occurred while processing the Daily Quest request"
            if request.url.path in _DAILY_QUEST_PATHS
            else "An unexpected server error occurred while retrieving dashboard details"
        )
        return send_api_error_response(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "Internal server error",
            error,
        )
