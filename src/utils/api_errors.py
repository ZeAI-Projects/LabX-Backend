"""Shared errors and response envelopes for the versioned API."""

from datetime import datetime, timezone
from http import HTTPStatus
from typing import Any
from uuid import uuid4

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException


class ApiError(Exception):
    """Represent a safe, client-facing business or validation error."""

    def __init__(self, status: int, error: str):
        super().__init__(error)
        self.status = status
        self.error = error


def utc_now() -> datetime:
    """Return an aware UTC timestamp."""
    return datetime.now(timezone.utc)


def envelope(request: Request, status: int, message: str, data: Any) -> dict:
    """Wrap successful responses using the supplied Swagger contract."""
    return {
        "status": status,
        "message": message,
        "data": data,
        "request_id": str(getattr(request.state, "request_id", uuid4())),
        "timestamp": utc_now().isoformat(),
    }


def error_response(request: Request, status: int, error: str) -> JSONResponse:
    """Return a consistent error without including input values or internal details."""
    payload = envelope(request, status, HTTPStatus(status).phrase, None)
    payload.pop("data")
    payload["error"] = error
    headers = {"WWW-Authenticate": "Bearer"} if status == 401 else None
    return JSONResponse(payload, status_code=status, headers=headers)


async def api_error_handler(request: Request, exc: ApiError) -> JSONResponse:
    """Translate application errors into their intended HTTP status."""
    return error_response(request, exc.status, exc.error)


async def validation_error_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    """Hide submitted values while identifying invalid field locations."""
    fields = [".".join(str(part) for part in item["loc"]) for item in exc.errors()]
    return error_response(request, 422, "Invalid fields: " + ", ".join(fields))


async def http_error_handler(request: Request, exc: HTTPException) -> JSONResponse:
    """Normalize framework errors such as malformed multipart requests."""
    return error_response(request, exc.status_code, str(exc.detail))
