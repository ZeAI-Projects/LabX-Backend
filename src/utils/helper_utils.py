import uuid
from datetime import datetime, timezone

from fastapi import status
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


def send_auth_response(
    status_code: int,
    message: str,
    data=None,
    error: str | None = None,
) -> JSONResponse:
    content: dict[str, object] = {
        "status": status_code,
        "message": message,
        "data": data,
        "request_id": str(uuid.uuid4()),
        "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }
    if error is not None:
        content["error"] = error
    return JSONResponse(status_code=status_code, content=content)


def send_error_response(
    status_code: int,
    message: str,
    error: str,
    error_code: str,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "status_code": status_code,
            "message": message,
            "data": None,
            "request_id": str(uuid.uuid4()),
            "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "error": error,
            "error_code": error_code,
        },
    )