import logging
import uuid
from datetime import datetime, timezone
from json import JSONDecodeError
from typing import Any

from fastapi import Request, Response, status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import TypeAdapter, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_session_request_id, rollback_session
from src.exceptions import (
    DatabaseConnectionError,
    InvalidChatConversationError,
    InvalidUserSelectionError,
)
from src.models.chat_schemas import (
    ChatCreateOrUpdateRequest,
    ChatDetailResponse,
    ChatRenameRequest,
)
from src.service import chats_service
from src.utils.helper_utils import (
    log_sanitized_exception,
    send_api_response,
    send_internal_error_response,
)

logger = logging.getLogger(__name__)
MOCK_USER_ID = uuid.UUID("8e8f55d4-0f9c-4b79-86ea-0f59a4b99ded")
CHAT_WRITE_REQUEST_ADAPTER = TypeAdapter(ChatCreateOrUpdateRequest)


# ============================================================
# API FOR FETCHING CHAT LIST
# ============================================================

async def get_chats(
    database: AsyncSession,
    search: str | None,
    page: int,
    limit: int,
    sort_by: str,
    sort_order: str,
) -> JSONResponse:
    """Return the paginated, filtered list of the mock user's active Chats."""
    request_id = get_session_request_id(database)
    try:
        chats = await chats_service.get_chats(
            database=database,
            search=search,
            page=page,
            limit=limit,
            sort_by=sort_by,
            sort_order=sort_order,
            user_id=MOCK_USER_ID,
        )
        if not await rollback_session(
            database,
            operation="get_chats read cleanup",
            request_id=request_id,
        ):
            return send_internal_error_response()
        return send_api_response(
            status_code=status.HTTP_200_OK,
            message="Chats retrieved successfully",
            data=jsonable_encoder(chats),
        )
    except InvalidUserSelectionError as exc:
        await rollback_session(
            database,
            operation="get_chats invalid user cleanup",
            request_id=request_id,
            original_exception=exc,
        )
        return send_api_response(
            status_code=status.HTTP_404_NOT_FOUND,
            message="Not Found",
            error="The requested user was not found or is inactive.",
        )
    except Exception as exc:
        await rollback_session(
            database,
            operation="get_chats error cleanup",
            request_id=request_id,
            original_exception=exc,
        )
        log_sanitized_exception(logger, "get_chats", request_id, exc)
        return send_internal_error_response()


# ============================================================
# API FOR FETCHING CHAT DETAILS
# ============================================================

async def get_chat_by_id(
    database: AsyncSession,
    chat_id: uuid.UUID,
) -> JSONResponse:
    """Handle a Chat detail request and map expected failures to API responses."""
    request_id = get_session_request_id(database)
    try:
        chat = await chats_service.get_chat_by_id(
            database=database,
            chat_id=chat_id,
            user_id=MOCK_USER_ID,
        )
        if not await rollback_session(
            database,
            operation="get_chat_by_id read cleanup",
            request_id=request_id,
        ):
            return send_api_response(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                message="Internal Server Error",
                error="A database failure prevented the request from being completed.",
            )
        if chat is None:
            return send_api_response(
                status_code=status.HTTP_404_NOT_FOUND,
                message="Not Found",
                error="The requested Chat or resource was not found.",
            )
        return send_api_response(
            status_code=status.HTTP_200_OK,
            message="Chat retrieved successfully",
            data={"chats": jsonable_encoder(chat)},
        )
    except InvalidUserSelectionError as exc:
        await rollback_session(
            database,
            operation="get_chat_by_id invalid user cleanup",
            request_id=request_id,
            original_exception=exc,
        )
        return send_api_response(
            status_code=status.HTTP_404_NOT_FOUND,
            message="Not Found",
            error="The requested user was not found or is inactive.",
        )
    except DatabaseConnectionError as exc:
        await rollback_session(
            database,
            operation="get_chat_by_id database error cleanup",
            request_id=request_id,
            original_exception=exc,
        )
        log_sanitized_exception(
            logger, "get_chat_by_id database failure", request_id, exc
        )
        return send_api_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            message="Internal Server Error",
            error="A database failure prevented the request from being completed.",
        )
    except InvalidChatConversationError as exc:
        await rollback_session(
            database,
            operation="get_chat_by_id invalid data cleanup",
            request_id=request_id,
            original_exception=exc,
        )
        log_sanitized_exception(
            logger, "get_chat_by_id invalid persisted data", request_id, exc
        )
        return send_api_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            message="Internal Server Error",
            error="The Chat conversation data is malformed.",
        )
    except Exception as exc:
        await rollback_session(
            database,
            operation="get_chat_by_id error cleanup",
            request_id=request_id,
            original_exception=exc,
        )
        log_sanitized_exception(logger, "get_chat_by_id", request_id, exc)
        return send_internal_error_response()


# ============================================================
# API FOR CREATING OR UPDATING A CHAT
# ============================================================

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
        if isinstance(payload, chats_service.ExistingChatRequest):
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

        chat, created = await chats_service.create_or_update_chat(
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
    except chats_service.ChatNotFoundError:
        return send_api_response(
            status_code=status.HTTP_404_NOT_FOUND,
            message="Not Found",
            error="The requested Chat was not found.",
        )
    except chats_service.RoadmapNotFoundError:
        return send_api_response(
            status_code=status.HTTP_404_NOT_FOUND,
            message="Not Found",
            error=(
                "The requested Roadmap was not found, is inactive, or is not "
                "owned by this user."
            ),
        )
    except chats_service.ChatWriteValidationError as exc:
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


# ============================================================
# API FOR RENAMING A CHAT
# ============================================================

async def rename_chat(
    request: Request,
    database: AsyncSession,
    chat_id: uuid.UUID,
) -> JSONResponse:
    """Handle a Chat rename request."""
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
            payload = ChatRenameRequest.model_validate(request_payload)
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

        chat_name = payload.chat_name
        chat = await chats_service.rename_chat(
            database=database,
            chat_id=chat_id,
            user_id=MOCK_USER_ID,
            chat_name=chat_name,
        )
        if chat is None:
            return send_api_response(
                status_code=status.HTTP_404_NOT_FOUND,
                message="Not Found",
                error="The requested Chat was not found.",
            )
        return send_api_response(
            status_code=status.HTTP_200_OK,
            message="Chat renamed successfully",
            data={"chats": jsonable_encoder(chat)},
        )
    except InvalidUserSelectionError:
        return send_api_response(
            status_code=status.HTTP_404_NOT_FOUND,
            message="Not Found",
            error="The requested user was not found or is inactive.",
        )
    except Exception as exc:
        log_sanitized_exception(logger, "rename_chat", request_id, exc)
        return send_internal_error_response()


# ============================================================
# API FOR DELETING A CHAT
# ============================================================

async def delete_chat(
    database: AsyncSession,
    chat_id: uuid.UUID,
) -> JSONResponse:
    """Handle a Chat soft-delete request."""
    request_id = get_session_request_id(database)
    try:
        deleted_chat_id = await chats_service.delete_chat(
            database=database,
            chat_id=chat_id,
            user_id=MOCK_USER_ID,
        )
        if deleted_chat_id is None:
            return send_api_response(
                status_code=status.HTTP_404_NOT_FOUND,
                message="Not Found",
                error="The requested Chat was not found.",
            )
        return send_api_response(
            status_code=status.HTTP_200_OK,
            message="Chat deleted successfully",
            data={
                "chat_uuid": str(deleted_chat_id),
                "deleted": True,
            },
        )
    except InvalidUserSelectionError:
        return send_api_response(
            status_code=status.HTTP_404_NOT_FOUND,
            message="Not Found",
            error="The requested user was not found or is inactive.",
        )
    except Exception as exc:
        log_sanitized_exception(logger, "delete_chat", request_id, exc)
        return send_internal_error_response()


# ============================================================
# API FOR FETCHING CHAT SUGGESTIONS
# ============================================================

async def get_suggestions(database: AsyncSession) -> JSONResponse:
    """Return up to four active global Chat suggestions."""
    request_id = get_session_request_id(database)
    try:
        suggestions = await chats_service.get_suggestions(database)
        if not await rollback_session(
            database,
            operation="get_suggestions read cleanup",
            request_id=request_id,
        ):
            return send_internal_error_response()
        return send_api_response(
            status_code=status.HTTP_200_OK,
            message="Suggestions retrieved successfully",
            data={"suggestions": jsonable_encoder(suggestions)},
        )
    except Exception as exc:
        await rollback_session(
            database,
            operation="get_suggestions error cleanup",
            request_id=request_id,
            original_exception=exc,
        )
        log_sanitized_exception(logger, "get_suggestions", request_id, exc)
        return send_internal_error_response()
