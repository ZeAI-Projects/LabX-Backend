import logging

from fastapi import status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_session_request_id, rollback_session
from src.service import suggestions_service
from src.utils.helper_utils import (
    log_sanitized_exception,
    send_api_response,
    send_internal_error_response,
)

logger = logging.getLogger(__name__)


async def get_suggestions(database: AsyncSession) -> JSONResponse:
    """Return up to four active global Chat suggestions."""
    request_id = get_session_request_id(database)
    try:
        suggestions = await suggestions_service.get_suggestions(database)
        if not await rollback_session(
            database,
            operation="GET /api/v1/suggestion read cleanup",
            request_id=request_id,
        ):
            return send_internal_error_response(request_id)
        return send_api_response(
            status_code=status.HTTP_200_OK,
            message="Suggestions retrieved successfully",
            data={"suggestions": jsonable_encoder(suggestions)},
            request_id=request_id,
        )
    except Exception as exc:
        await rollback_session(
            database,
            operation="GET /api/v1/suggestion error cleanup",
            request_id=request_id,
            original_exception=exc,
        )
        log_sanitized_exception(logger, "GET /api/v1/suggestion", request_id, exc)
        return send_internal_error_response(request_id)
