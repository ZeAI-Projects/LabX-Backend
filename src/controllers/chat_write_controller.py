import logging
from datetime import datetime, timezone
from json import JSONDecodeError
from typing import Any

from fastapi import Request, Response, status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import TypeAdapter, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_session_request_id
from src.controllers.mock_identity import MOCK_USER_ID
from src.exceptions import InvalidUserSelectionError
from src.models.chat_detail_schemas import ChatDetailResponse
from src.models.chat_write_schemas import (
    ChatCreateOrUpdateRequest,
    ExistingChatRequest,
)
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
CHAT_WRITE_REQUEST_ADAPTER = TypeAdapter(ChatCreateOrUpdateRequest)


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
    request: Request,
    database: AsyncSession,
    response: Response,
) -> ChatDetailResponse | JSONResponse:
    """Handle Chat creation and conversation update requests."""
    request_id = get_session_request_id(database)
    try:
        try:
            request_payload = await request.json()
        except (JSONDecodeError, UnicodeDecodeError):
            return send_api_response(
                status_code=status.HTTP_400_BAD_REQUEST,
                message="Bad Request",
                error="Request body must contain valid JSON",
            )

        try:
            payload = CHAT_WRITE_REQUEST_ADAPTER.validate_python(request_payload)
        except ValidationError as exc:
            errors = exc.errors(include_input=False)
            validation_error = "; ".join(
                f"{'.'.join(str(part) for part in error['loc'])}: {error['msg']}"
                for error in errors
            )
            return send_api_response(
                status_code=status.HTTP_400_BAD_REQUEST,
                message="Bad Request",
                error=validation_error or "Request body is invalid",
            )

        chat_type = payload.chat_type
        chat_conversation = payload.chat_conversation
        if isinstance(payload, ExistingChatRequest):
            chat_uuid = payload.chat_uuid
            chat_name = payload.chat_name
            description = None
            roadmap_uuid = payload.roadmap_uuid
            update_roadmap = "roadmap_uuid" in payload.model_fields_set
        else:
            chat_uuid = None
            chat_name = payload.chat_name
            description = payload.description
            roadmap_uuid = payload.roadmap_uuid
            update_roadmap = False

        chat, created = await create_or_update_chat_service(
            database=database,
            chat_type=chat_type,
            chat_uuid=chat_uuid,
            chat_name=chat_name,
            description=description,
            roadmap_uuid=roadmap_uuid,
            update_roadmap=update_roadmap,
            chat_conversation=chat_conversation,
            user_id=MOCK_USER_ID,
        )
        if created:
            response.status_code = status.HTTP_201_CREATED
            return ChatDetailResponse.model_validate(
                {
                    "status": status.HTTP_201_CREATED,
                    "message": "New Chat created successfully",
                    "timestamp": datetime.now(timezone.utc),
                    "data": {"chats": _to_chat_detail_api_shape(jsonable_encoder(chat))},
                }
            )
        response.status_code = status.HTTP_200_OK
        return ChatDetailResponse.model_validate(
            {
                "status": status.HTTP_200_OK,
                "message": "Existing Chat updated successfully",
                "timestamp": datetime.now(timezone.utc),
                "data": {"chats": _to_chat_detail_api_shape(jsonable_encoder(chat))},
            }
        )
    except ChatNotFoundError:
        return send_api_response(
            status_code=status.HTTP_404_NOT_FOUND,
            message="Not Found",
            error="The requested Chat was not found.",
        )
    except RoadmapNotFoundError:
        return send_api_response(
            status_code=status.HTTP_404_NOT_FOUND,
            message="Not Found",
            error=(
                "The requested Roadmap was not found, is inactive, or is not "
                "owned by this user."
            ),
        )
    except ChatWriteValidationError as exc:
        return send_api_response(
            status_code=status.HTTP_400_BAD_REQUEST,
            message="Bad Request",
            error=str(exc),
        )
    except InvalidUserSelectionError:
        return send_api_response(
            status_code=status.HTTP_404_NOT_FOUND,
            message="Not Found",
            error="The requested user was not found or is inactive.",
        )
    except Exception as exc:
        log_sanitized_exception(logger, "create_or_update_chat", request_id, exc)
        return send_internal_error_response()
