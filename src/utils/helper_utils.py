import uuid
from typing import Any

from fastapi import status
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