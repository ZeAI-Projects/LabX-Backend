import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi.responses import JSONResponse


def validation_error_details(
    errors: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    validation_errors = []
    sources = {"body", "path", "query", "header", "cookie"}
    for error in errors:
        location = list(error.get("loc", ()))
        field_location = (
            location[1:]
            if location and location[0] in sources
            else location
        )
        validation_errors.append(
            {
                "field": ".".join(str(part) for part in field_location) or "request",
                "location": location,
                "message": error.get("msg", "Invalid value"),
            }
        )
    return {"validation_errors": validation_errors}


def events_success(status_code: int, message: str, data) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "status": status_code,
            "message": message,
            "data": data,
            "request_id": str(uuid.uuid4()),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )


def events_error(status_code: int, message: str, code: str, details=None) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "status": status_code,
            "message": message,
            "error": {
                "code": code,
                "details": {} if details is None else details,
            },
            "request_id": str(uuid.uuid4()),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )
