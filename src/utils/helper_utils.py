import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse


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


def send_api_response(
    status_code: int,
    message: str,
    data: Any | None = None,
    error: str | None = None,
) -> JSONResponse:
    """Build a Chat API response with request metadata."""
    content: dict[str, Any] = {
        "status": status_code,
        "message": message,
        "request_id": str(uuid.uuid4()),
        "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }
    if error is None:
        content["data"] = data
    else:
        content["error"] = error

    return JSONResponse(
        status_code=status_code,
        content=jsonable_encoder(content),
    )