import uuid
from collections.abc import Mapping
from datetime import datetime, timezone
from typing import Any

from fastapi import status
from fastapi.responses import JSONResponse


def normalize_uuid(value: str | None) -> str | None:
    """Return a canonical UUID string, or None when the value is missing or invalid."""
    if value is None:
        return None
    try:
        return str(uuid.UUID(value))
    except ValueError:
        return None


def utc_timestamp() -> str:
    """Return the current UTC time in the API timestamp format."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace(
        "+00:00",
        "Z",
    )


def send_response(
    status_code: int = status.HTTP_200_OK,
    status_message: str = "Success",
    data: Any = None,
) -> JSONResponse:
    """Build the shared legacy API response envelope."""
    return JSONResponse(
        status_code=status_code,
        content={
            "status_code": status_code,
            "status_message": status_message,
            "data": data,
        },
    )


def send_api_error_response(
    status_code: int,
    message: str,
    error: str,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    """Build the shared standardized API error response envelope."""
    return JSONResponse(
        status_code=status_code,
        headers=headers,
        content={
            "status": status_code,
            "message": message,
            "error": error,
            "request_id": str(uuid.uuid4()),
            "timestamp": utc_timestamp(),
        },
    )

def send_error_response(
    status_code: int,
    message: str,
    error: str,
    error_code: str | None = None,
) -> JSONResponse:
    """Build the standardized response for unexpected API errors."""

    response = {
        "status": status_code,
        "message": message,
        "error": error,
        "request_id": str(uuid.uuid4()),
        "timestamp": utc_timestamp(),
    }

    if error_code is not None:
        response["error_code"] = error_code

    return JSONResponse(
        status_code=status_code,
        content=response,
    )
