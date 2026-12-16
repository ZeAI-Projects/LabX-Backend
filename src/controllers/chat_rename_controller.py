import logging
import uuid
from json import JSONDecodeError

from fastapi import Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import ValidationError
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
        chat = await rename_chat_service(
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
        log_sanitized_exception(logger, "PATCH /api/v1/chats/{chatId}", request_id, exc)
        return send_internal_error_response()
