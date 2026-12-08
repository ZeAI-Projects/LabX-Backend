import logging

from fastapi import status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_session_request_id, rollback_session
from src.service import chats_service
from src.utils.helper_utils import log_sanitized_exception, send_api_response

logger = logging.getLogger(__name__)


async def get_chats(
    database: AsyncSession,
    search: str | None,
    page: int,
    limit: int,
    sort_by: str,
    sort_order: str,
) -> JSONResponse:
    """Return paginated summaries for active Founder Chats."""
    request_id = get_session_request_id(database)
    try:
        chats = await chats_service.get_chats(
            database=database,
            search=search,
            page=page,
            limit=limit,
            sort_by=sort_by,
            sort_order=sort_order,
        )
        if not await rollback_session(
            database,
            operation="GET /api/chats read cleanup",
            request_id=request_id,
        ):
            return send_api_response(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                message="Internal Server Error",
                error="The request could not be completed due to an internal error.",
                request_id=request_id,
            )
        return send_api_response(
            status_code=status.HTTP_200_OK,
            message="Chats retrieved successfully",
            data=jsonable_encoder(chats),
            request_id=request_id,
        )
    except Exception as exc:
        await rollback_session(
            database,
            operation="GET /api/chats error cleanup",
            request_id=request_id,
            original_exception=exc,
        )
        log_sanitized_exception(logger, "GET /api/chats", request_id, exc)
        return send_api_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            message="Internal Server Error",
            error="The request could not be completed due to an internal error.",
            request_id=request_id,
        )
