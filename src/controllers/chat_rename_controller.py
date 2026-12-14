import logging
import uuid

from fastapi import status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_session_request_id
from src.controllers.mock_identity import MOCK_USER_ID
from src.exceptions import InvalidUserSelectionError
from src.models.chat_rename_schemas import ChatRenameRequest
from src.service.chat_rename_service import rename_chat as rename_chat_service
from src.utils.helper_utils import (
    log_sanitized_exception,
    send_api_response,
    send_internal_error_response,
)

logger = logging.getLogger(__name__)


async def rename_chat(
    database: AsyncSession,
    chat_id: uuid.UUID,
    request: ChatRenameRequest,
) -> JSONResponse:
    """Handle a Chat rename request."""
    request_id = get_session_request_id(database)
    try:
        chat = await rename_chat_service(
            database=database,
            chat_id=chat_id,
            user_id=MOCK_USER_ID,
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
    except InvalidUserSelectionError:
        return send_api_response(
            status_code=status.HTTP_404_NOT_FOUND,
            message="Not Found",
            error="The requested user was not found or is inactive.",
            request_id=request_id,
        )
    except Exception as exc:
        log_sanitized_exception(logger, "PATCH /api/v1/chats/{chatId}", request_id, exc)
        return send_internal_error_response(request_id)
