import logging
import uuid
from datetime import datetime, timezone

from fastapi import status as http_status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from src.service import achievements_service
from src.utils.helper_utils import send_error_response
from src.validators.achievements_validations import validate_achievement_list_params


logger = logging.getLogger(__name__)
MOCK_USER_ID = uuid.UUID("8e8f55d4-0f9c-4b79-86ea-0f59a4b99ded")


def _timestamp() -> str:
    """Return the UTC response timestamp used by the Swagger contract."""
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _success_response(status_code: int, data: object) -> JSONResponse:
    """Build the achievement API success response."""
    return JSONResponse(
        status_code=status_code,
        content={
            "status": status_code,
            "msg": "success",
            "data": jsonable_encoder(data),
            "request_id": str(uuid.uuid4()),
            "timestamp": _timestamp(),
        },
    )


def _error_response(
    status_code: int,
    message: str,
    error: str,
    error_code: str,
) -> JSONResponse:
    """Build the achievement API error response."""
    return send_error_response(
        status_code=status_code,
        message=message,
        error=error,
        error_code=error_code,
    )


async def get_achievements(
    database: AsyncSession,
    status: str | None = None,
    search: str | None = None,
    category: str | None = None,
    sort: str | None = None,
    page: int = 1,
    limit: int = 10,
    user_id: uuid.UUID | None = None,
) -> JSONResponse:
    """Handle the achievement list HTTP request."""
    try:
        validation_error = validate_achievement_list_params(
            status,
            category,
            sort,
            page,
            limit,
        )
        if validation_error:
            return _error_response(
                http_status.HTTP_400_BAD_REQUEST,
                "Bad Request",
                "Invalid query parameters",
                "BAD_REQUEST",
            )
        user_id = MOCK_USER_ID
        print(status,'statussss')
        achievements = await achievements_service.get_achievements(
            database,
            achievement_status=status,
            search=search,
            category=category,
            sort=sort,
            page=page,
            limit=limit,
            user_id=user_id,
        )
        print(achievements,'asqqqqqqqqqqqq')
        return _success_response(http_status.HTTP_200_OK, achievements)
    except Exception:
        logger.exception("Unexpected error while retrieving achievements")
        return _error_response(
            http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            "Internal Server Error",
            "An unexpected error occurred while retrieving achievements",
            "INTERNAL_SERVER_ERROR",
        )


async def get_achievement_by_uuid(
    achievement_uuid: uuid.UUID,
    database: AsyncSession,
) -> JSONResponse:
    """Handle the achievement detail HTTP request."""
    try:
        achievement = await achievements_service.get_achievement_by_uuid(
            database,
            achievement_uuid,
            user_id=MOCK_USER_ID,
        )
        if achievement is None:
            return _error_response(
                http_status.HTTP_404_NOT_FOUND,
                "Not Found",
                "Achievement not found",
                "NOT_FOUND",
            )
        return _success_response(http_status.HTTP_200_OK, achievement)
    except Exception:
        logger.exception("Unexpected error while retrieving achievement details")
        return _error_response(
            http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            "Internal Server Error",
            "An unexpected error occurred while retrieving achievement details",
            "INTERNAL_SERVER_ERROR",
        )
