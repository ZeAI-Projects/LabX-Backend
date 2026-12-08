import logging
import uuid

from fastapi import status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_session_request_id
from src.models.chat_write_schemas import ChatCreateOrUpdateRequest
from src.service.chat_write_service import (
    ChatNotFoundError,
    ChatWriteValidationError,
    FounderResolutionError,
    create_or_update_chat as create_or_update_chat_service,
)
from src.utils.helper_utils import log_sanitized_exception, send_api_response

logger = logging.getLogger(__name__)


async def create_or_update_chat(
    database: AsyncSession,
    request: ChatCreateOrUpdateRequest,
) -> JSONResponse:
    request_id = get_session_request_id(database)
    try:
        chat, created = await create_or_update_chat_service(
            database=database,
            request=request,
        )
        if created:
            return send_api_response(
                status_code=status.HTTP_201_CREATED,
                message="New Chat created successfully",
                data={"chats": jsonable_encoder(chat)},
                request_id=request_id,
            )
        return send_api_response(
            status_code=status.HTTP_200_OK,
            message="Existing Chat updated successfully",
            data={"chats": jsonable_encoder(chat)},
            request_id=request_id,
        )
    except ChatNotFoundError:
        return send_api_response(
            status_code=status.HTTP_404_NOT_FOUND,
            message="Not Found",
            error="The requested Chat was not found.",
            request_id=request_id,
        )
    except ChatWriteValidationError as exc:
        return send_api_response(
            status_code=status.HTTP_400_BAD_REQUEST,
            message="Bad Request",
            error=str(exc),
            request_id=request_id,
        )
    except FounderResolutionError as exc:
        log_sanitized_exception(logger, "POST /api/chats Founder resolution", request_id, exc)
        return _internal_error(request_id)
    except Exception as exc:
        log_sanitized_exception(logger, "POST /api/chats", request_id, exc)
        return _internal_error(request_id)


def _internal_error(request_id: uuid.UUID) -> JSONResponse:
    return send_api_response(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        message="Internal Server Error",
        error="The request could not be completed due to an internal error.",
        request_id=request_id,
    )
