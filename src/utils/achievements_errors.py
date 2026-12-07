"""Shared exceptions and error-envelope helpers for Achievements routes."""

from datetime import datetime, timezone
from uuid import UUID, uuid4

from fastapi import Request
from fastapi.responses import JSONResponse


class AchievementNotFoundError(Exception):
    """Raised when an achievement is not available to the authenticated founder."""


class AuthenticationRequiredError(Exception):
    """Raised when the existing authentication layer supplies no founder identity."""


class AchievementDataUnavailableError(Exception):
    """Raised when required criteria or progress data is not available."""


class AchievementRepositoryError(Exception):
    """Raised when the repository cannot read the configured database schema."""


def request_id_for(request: Request) -> UUID:
    """Return a middleware request UUID when valid, otherwise create one."""
    candidate = getattr(request.state, "request_id", None)
    try:
        return UUID(str(candidate)) if candidate else uuid4()
    except (ValueError, TypeError, AttributeError):
        return uuid4()


def build_error_response(
    request: Request,
    status_code: int,
    error: str,
    message: str,
    error_code: str,
) -> JSONResponse:
    """Build the documented error response without leaking internal details."""
    return JSONResponse(
        status_code=status_code,
        content={
            "status": status_code,
            "error": error,
            "request_id": str(request_id_for(request)),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "message": message,
            "error_code": error_code,
        },
    )
