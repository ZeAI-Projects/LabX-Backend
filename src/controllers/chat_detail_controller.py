import logging
import uuid

from fastapi import status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_session_request_id, rollback_session
from src.exceptions import (
    DatabaseConnectionError,
    InvalidChatConversationError,
    InvalidFounderSelectionError,
)
from src.service import chat_detail_service
from src.utils.helper_utils import log_sanitized_exception, send_api_response

logger = logging.getLogger(__name__)


async def get_chat_by_id(
    database: AsyncSession,
    chat_id: uuid.UUID,
    founder_id: uuid.UUID,
) -> JSONResponse:
    """Handle a Chat detail request and map expected failures to API responses."""
    request_id = get_session_request_id(database)
    try:
        chat = await chat_detail_service.get_chat_by_id(
            database=database,
            chat_id=chat_id,
            founder_id=founder_id,
        )
        if not await rollback_session(
            database,
            operation="GET /api/chats/{chatId} read cleanup",
            request_id=request_id,
        ):
            return send_api_response(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                message="Internal Server Error",
                error="A database failure prevented the request from being completed.",
                request_id=request_id,
            )
        if chat is None:
            return send_api_response(
                status_code=status.HTTP_404_NOT_FOUND,
                message="Not Found",
                error="The requested Chat or resource was not found.",
                request_id=request_id,
            )
        return send_api_response(
            status_code=status.HTTP_200_OK,
            message="Chat retrieved successfully",
            data={"chats": jsonable_encoder(chat)},
            request_id=request_id,
        )
    except InvalidFounderSelectionError as exc:
        await rollback_session(
            database,
            operation="GET /api/chats/{chatId} invalid Founder cleanup",
            request_id=request_id,
            original_exception=exc,
        )
        return send_api_response(
            status_code=status.HTTP_404_NOT_FOUND,
            message="Not Found",
            error="The requested Founder was not found or is inactive.",
            request_id=request_id,
        )
    except DatabaseConnectionError as exc:
        await rollback_session(
            database,
            operation="GET /api/chats/{chatId} database error cleanup",
            request_id=request_id,
            original_exception=exc,
        )
        log_sanitized_exception(
            logger, "GET /api/chats/{chatId} database failure", request_id, exc
        )
        return send_api_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            message="Internal Server Error",
            error="A database failure prevented the request from being completed.",
            request_id=request_id,
        )
    except InvalidChatConversationError as exc:
        await rollback_session(
            database,
            operation="GET /api/chats/{chatId} invalid data cleanup",
            request_id=request_id,
            original_exception=exc,
        )
        log_sanitized_exception(
            logger, "GET /api/chats/{chatId} invalid persisted data", request_id, exc
        )
        return send_api_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            message="Internal Server Error",
            error="The Chat conversation data is malformed.",
            request_id=request_id,
        )
    except Exception as exc:
        await rollback_session(
            database,
            operation="GET /api/chats/{chatId} error cleanup",
            request_id=request_id,
            original_exception=exc,
        )
        log_sanitized_exception(logger, "GET /api/chats/{chatId}", request_id, exc)
        return send_api_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            message="Internal Server Error",
            error="An unexpected error occurred.",
            request_id=request_id,
        )
