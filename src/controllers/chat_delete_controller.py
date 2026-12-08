import logging
import uuid

from fastapi import status
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_session_request_id
from src.service.chat_delete_service import (
    FounderResolutionError,
    delete_chat as delete_chat_service,
)
from src.utils.helper_utils import log_sanitized_exception, send_api_response

logger = logging.getLogger(__name__)


async def delete_chat(
    database: AsyncSession,
    chat_id: uuid.UUID,
) -> JSONResponse:
    request_id = get_session_request_id(database)
    try:
        deleted_chat_id = await delete_chat_service(
            database=database,
            chat_id=chat_id,
        )
        if deleted_chat_id is None:
            return send_api_response(
                status_code=status.HTTP_404_NOT_FOUND,
                message="Not Found",
                error="The requested Chat was not found.",
                request_id=request_id,
            )
        return send_api_response(
            status_code=status.HTTP_200_OK,
            message="Chat deleted successfully",
            data={
                "chat_uuid": str(deleted_chat_id),
                "deleted": True,
            },
            request_id=request_id,
        )
    except FounderResolutionError as exc:
        log_sanitized_exception(
            logger, "DELETE /api/chats/{chatId} Founder resolution", request_id, exc
        )
        return _internal_error(request_id)
    except Exception as exc:
        log_sanitized_exception(logger, "DELETE /api/chats/{chatId}", request_id, exc)
        return _internal_error(request_id)


def _internal_error(request_id: uuid.UUID) -> JSONResponse:
    return send_api_response(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        message="Internal Server Error",
        error="The request could not be completed due to an internal error.",
        request_id=request_id,
    )
