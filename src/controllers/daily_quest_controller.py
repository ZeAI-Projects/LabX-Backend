
"""Thin Daily Quest HTTP handlers."""

import logging
import uuid
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from fastapi import Request, status as http_status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from src.service import daily_quest_service
from src.exceptions import (
    DailyQuestRepositoryError,
    DailyQuestValidationError,
)
from src.models.daily_quest_schemas import (
    DailyQuestCompletionRequest,
    DailyQuestCompletionResponse,
    DailyQuestListResponse,
)
from src.utils.helper_utils import send_api_error_response


logger = logging.getLogger(__name__)


def _timestamp() -> str:
    """Return the UTC response timestamp used by the Swagger contract."""
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _success_response(
    status_code: int,
    data: object,
    message: str,
) -> JSONResponse:
    """Build the Daily Quest API success response."""

    return JSONResponse(
        status_code=status_code,
        content={
            "status": status_code,
            "message": message,
            "data": jsonable_encoder(data),
            "request_id": str(uuid.uuid4()),
            "timestamp": _timestamp(),
        },
    )


def _error_response(
    status_code: int,
    message: str,
    error: str,
) -> JSONResponse:
    """Build the standardized Daily Quest API error response."""

    return send_api_error_response(
        status_code=status_code,
        message=message,
        error=error,
    )


async def get_daily_quests(
    database: AsyncSession,
    user_id: UUID,
) -> JSONResponse:
    """
    Retrieve the active Daily Quest catalogue
    for an authenticated founder.
    """

    try:
        # 1. Retrieve active Daily Quests.
        quests: list[dict[str, Any]] = (
            await daily_quest_service.list_daily_quests(
                database=database,
            )
        )

        # 2. Validate the response.
        response = DailyQuestListResponse(
            status=http_status.HTTP_200_OK,
            message="Daily quests retrieved",
            data={"quests": quests},
            request_id=uuid.uuid4(),
            timestamp=_timestamp(),
        )

        # 3. Return successful response.
        return _success_response(
            http_status.HTTP_200_OK,
            response.data,
            response.message,
        )

    except DailyQuestRepositoryError:
        logger.exception(
            "Daily Quest repository error for user %s",
            user_id,
        )

        return _error_response(
            http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            "Internal Server Error",
            "An unexpected error occurred while retrieving Daily Quests",
        )

    except Exception:
        logger.exception(
            "Unexpected error while retrieving Daily Quests for user %s",
            user_id,
        )

        return _error_response(
            http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            "Internal Server Error",
            "An unexpected error occurred while retrieving Daily Quests",
        )


async def submit_daily_quest(
    database: AsyncSession,
    user_id: UUID,
    request: DailyQuestCompletionRequest,
) -> JSONResponse:
    """
    Submit an authenticated founder's Daily Quest response.
    """

    try:
        # 1. Submit the quest response for the authenticated founder.
        await daily_quest_service.submit_daily_quest(
            database=database,
            user_id=user_id,
            quest_uuid=request.quest_uuid,
            quest_description=request.quest_description,
            
        )

        # 2. Validate the response.
        response = DailyQuestCompletionResponse(
            status=http_status.HTTP_200_OK,
            message="Quest response accepted.",
            data={},
            request_id=uuid.uuid4(),
            timestamp=_timestamp(),
        )

        # 3. Return successful response.
        return _success_response(
            http_status.HTTP_200_OK,
            response.data,
            response.message,
        )

    except DailyQuestValidationError as exc:
        logger.warning(
            "Daily Quest validation failed for user %s: %s",
            user_id,
            str(exc),
            
        )

        return _error_response(
            http_status.HTTP_400_BAD_REQUEST,
            "Bad Request",
            str(exc),
        )

    except DailyQuestRepositoryError:
        logger.exception(
            "Daily Quest repository error for user %s",
            user_id,
        )

        return _error_response(
            http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            "Internal Server Error",
            "An unexpected error occurred while submitting the Daily Quest response",
        )

    except Exception:
        logger.exception(
            "Unexpected error while submitting Daily Quest for user %s",
            user_id,
        )

        return _error_response(
            http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            "Internal Server Error",
            "An unexpected error occurred while submitting the Daily Quest response",
        )