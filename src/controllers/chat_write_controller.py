import logging

from fastapi import status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_session_request_id
from src.exceptions import InvalidFounderSelectionError
from src.models.chat_write_schemas import ChatCreateOrUpdateRequest
from src.service.chat_write_service import (
    ChatNotFoundError,
    ChatWriteValidationError,
    RoadmapNotFoundError,
    create_or_update_chat as create_or_update_chat_service,
)
from src.utils.helper_utils import (
    log_sanitized_exception,
    send_api_response,
    send_internal_error_response,
)

logger = logging.getLogger(__name__)


async def create_or_update_chat(
    database: AsyncSession,
    request: ChatCreateOrUpdateRequest,
) -> JSONResponse:
    """Handle Chat creation and conversation update requests."""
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
    except RoadmapNotFoundError:
        return send_api_response(
            status_code=status.HTTP_404_NOT_FOUND,
            message="Not Found",
            error=(
                "The requested Roadmap was not found, is inactive, or is not "
                "owned by this Founder."
            ),
            request_id=request_id,
        )
    except ChatWriteValidationError as exc:
        return send_api_response(
            status_code=status.HTTP_400_BAD_REQUEST,
            message="Bad Request",
            error=str(exc),
            request_id=request_id,
        )
    except InvalidFounderSelectionError:
        return send_api_response(
            status_code=status.HTTP_404_NOT_FOUND,
            message="Not Found",
            error="The requested Founder was not found or is inactive.",
            request_id=request_id,
        )
    except Exception as exc:
        log_sanitized_exception(logger, "POST /api/chats", request_id, exc)
        return send_internal_error_response(request_id)
