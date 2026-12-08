import logging
import uuid

from fastapi import status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_session_request_id
from src.models.chat_rename_schemas import ChatRenameRequest
from src.service.chat_rename_service import FounderResolutionError, rename_chat as rename_chat_service
from src.utils.helper_utils import log_sanitized_exception, send_api_response

logger = logging.getLogger(__name__)


async def rename_chat(
    database: AsyncSession,
    chat_id: uuid.UUID,
    request: ChatRenameRequest,
) -> JSONResponse:
    request_id = get_session_request_id(database)
    try:
        chat = await rename_chat_service(
            database=database,
            chat_id=chat_id,
            chat_name=request.chat_name,
        )
        if chat is None:
            return send_api_response(
                status_code=status.HTTP_404_NOT_FOUND,
                message="Not Found",
                error="The requested Chat was not found.",
                request_id=request_id,
            )
        return send_api_response(
            status_code=status.HTTP_200_OK,
            message="Chat renamed successfully",
            data={"chats": jsonable_encoder(chat)},
            request_id=request_id,
        )
    except FounderResolutionError as exc:
        log_sanitized_exception(
            logger, "PATCH /api/chats/{chatId} Founder resolution", request_id, exc
        )
        return _internal_error(request_id)
    except Exception as exc:
        log_sanitized_exception(logger, "PATCH /api/chats/{chatId}", request_id, exc)
        return _internal_error(request_id)


def _internal_error(request_id: uuid.UUID) -> JSONResponse:
    return send_api_response(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        message="Internal Server Error",
        error="The request could not be completed due to an internal error.",
        request_id=request_id,
    )
