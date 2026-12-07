import uuid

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