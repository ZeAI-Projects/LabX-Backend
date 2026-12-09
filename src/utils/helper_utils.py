import logging
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse


def get_or_create_request_id(request: Request) -> uuid.UUID:
    """Return the request's UUID, creating and storing one when absent."""
    request_id = getattr(request.state, "request_id", None)
    if not isinstance(request_id, uuid.UUID):
        request_id = uuid.uuid4()
        request.state.request_id = request_id
    return request_id


def log_sanitized_exception(
    logger: logging.Logger,
    operation: str,
    request_id: str | uuid.UUID,
    exception: BaseException,
) -> None:
    """Log exception type context and its traceback without exposing it to clients."""
    cause = exception.__cause__
    logger.error(
        "%s failed request_id=%s exception_type=%s cause_type=%s",
        operation,
        request_id,
        type(exception).__name__,
        type(cause).__name__ if cause is not None else "None",
        exc_info=(type(exception), exception, exception.__traceback__),
    )


def is_valid_uuid(value: str) -> bool:
    """Return whether a string can be parsed as a UUID."""
    try:
        uuid.UUID(value)
        return True
    except ValueError:
        return False


def send_response(
    status_code: int = status.HTTP_200_OK,
    status_message: str = "Success",
    data: Any | None = None,
) -> JSONResponse:
    """Build the legacy status_code/status_message response envelope."""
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
    request_id: str | uuid.UUID | None = None,
) -> JSONResponse:
    """Build a Chat API response with request ID and UTC timestamp metadata."""
    response_request_id = str(request_id or uuid.uuid4())
    content: dict[str, Any] = {
        "status": status_code,
        "message": message,
        "request_id": response_request_id,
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


def send_internal_error_response(
    request_id: str | uuid.UUID,
) -> JSONResponse:
    """Build the existing sanitized 500 response for Chat and Suggestions APIs."""
    return send_api_response(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        message="Internal Server Error",
        error="The request could not be completed due to an internal error.",
        request_id=request_id,
    )