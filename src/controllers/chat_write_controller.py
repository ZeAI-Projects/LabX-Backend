import logging
from datetime import datetime, timezone
from typing import Any

from fastapi import Response, status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_session_request_id
from src.controllers.mock_identity import MOCK_USER_ID
from src.exceptions import InvalidUserSelectionError
from src.models.chat_detail_schemas import ChatDetailResponse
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


def _to_chat_detail_api_shape(chat: dict[str, Any]) -> dict[str, Any]:
    """Map persisted message fields to the public Chat detail response shape."""
    chat_detail = dict(chat)
    conversation: list[dict[str, Any]] = []
    for message in chat.get("chat_conversation", []):
        api_message = dict(message)
        api_message["role"] = "bot" if api_message["role"] == "assistant" else "user"
        api_message["chat_message"] = api_message.pop("content")
        conversation.append(api_message)
    chat_detail["chat_conversation"] = conversation
    return chat_detail


async def create_or_update_chat(
    database: AsyncSession,
    request: ChatCreateOrUpdateRequest,
    response: Response,
) -> ChatDetailResponse | JSONResponse:
    """Handle Chat creation and conversation update requests."""
    request_id = get_session_request_id(database)
    try:
        chat, created = await create_or_update_chat_service(
            database=database,
            request=request,
            user_id=MOCK_USER_ID,
        )
        if created:
            response.status_code = status.HTTP_201_CREATED
            return ChatDetailResponse.model_validate(
                {
                    "status": status.HTTP_201_CREATED,
                    "message": "New Chat created successfully",
                    "request_id": request_id,
                    "timestamp": datetime.now(timezone.utc),
                    "data": {"chats": _to_chat_detail_api_shape(jsonable_encoder(chat))},
                }
            )
        response.status_code = status.HTTP_200_OK
        return ChatDetailResponse.model_validate(
            {
                "status": status.HTTP_200_OK,
                "message": "Existing Chat updated successfully",
                "request_id": request_id,
                "timestamp": datetime.now(timezone.utc),
                "data": {"chats": _to_chat_detail_api_shape(jsonable_encoder(chat))},
            }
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
                "owned by this user."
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
    except InvalidUserSelectionError:
        return send_api_response(
            status_code=status.HTTP_404_NOT_FOUND,
            message="Not Found",
            error="The requested user was not found or is inactive.",
            request_id=request_id,
        )
    except Exception as exc:
        log_sanitized_exception(logger, "POST /api/v1/chats", request_id, exc)
        return send_internal_error_response(request_id)
