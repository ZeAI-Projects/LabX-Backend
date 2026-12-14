import logging

from fastapi import status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_session_request_id, rollback_session
from src.exceptions import InvalidUserSelectionError
from src.controllers.mock_identity import MOCK_USER_ID
from src.service import chats_service
from src.utils.helper_utils import (
    log_sanitized_exception,
    send_api_response,
    send_internal_error_response,
)

logger = logging.getLogger(__name__)


async def get_chats(
    database: AsyncSession,
    search: str | None,
    page: int,
    limit: int,
    sort_by: str,
    sort_order: str,
) -> JSONResponse:
    """Return the paginated, filtered list of the mock user's active Chats."""
    request_id = get_session_request_id(database)
    try:
        chats = await chats_service.get_chats(
            database=database,
            search=search,
            page=page,
            limit=limit,
            sort_by=sort_by,
            sort_order=sort_order,
            user_id=MOCK_USER_ID,
        )
        if not await rollback_session(
            database,
            operation="GET /api/v1/chats read cleanup",
            request_id=request_id,
        ):
            return send_internal_error_response(request_id)
        return send_api_response(
            status_code=status.HTTP_200_OK,
            message="Chats retrieved successfully",
            data=jsonable_encoder(chats),
            request_id=request_id,
        )
    except InvalidUserSelectionError as exc:
        await rollback_session(
            database,
            operation="GET /api/v1/chats invalid user cleanup",
            request_id=request_id,
            original_exception=exc,
        )
        return send_api_response(
            status_code=status.HTTP_404_NOT_FOUND,
            message="Not Found",
            error="The requested user was not found or is inactive.",
            request_id=request_id,
        )
    except Exception as exc:
        await rollback_session(
            database,
            operation="GET /api/v1/chats error cleanup",
            request_id=request_id,
            original_exception=exc,
        )
        log_sanitized_exception(logger, "GET /api/v1/chats", request_id, exc)
        return send_internal_error_response(request_id)
