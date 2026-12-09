import uuid
from datetime import datetime, timezone

from fastapi import status
from fastapi.responses import JSONResponse


def send_error_response(
    status_code: int,
    message: str,
    error: str,
    error_code: str,
) -> JSONResponse:
    """Create a consistent API error response."""
    return JSONResponse(
        status_code=status_code,
        content={
            "status": status_code,
            "message": message,
            "error": error,
            "request_id": str(uuid.uuid4()),
            "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "error_code": error_code,
        },
    )


def is_valid_uuid(value: str) -> bool:
    try:
        uuid.UUID(value)
        return True
    except ValueError:
        return False


def send_response(
    status_code: int = status.HTTP_200_OK,
    status_message: str = "Success",
    data=None,
):
    return JSONResponse(
        status_code=status_code,
        content={
            "status_code": status_code,
            "status_message": status_message,
            "data": data,
        },
    )