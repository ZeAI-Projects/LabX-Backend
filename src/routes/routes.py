import uuid
from collections.abc import Awaitable, Callable
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.responses import Response
from fastapi.routing import APIRoute
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db_session
from src.controllers.achievements_controller import get_achievements
from src.controllers.chat_delete_controller import delete_chat
from src.controllers.chat_detail_controller import get_chat_by_id
from src.controllers.chat_rename_controller import rename_chat
from src.controllers.chats_controller import get_chats
from src.controllers.chat_write_controller import create_or_update_chat
from src.controllers.suggestions_controller import get_suggestions
from src.models.chat_detail_schemas import ChatDetailResponse
from src.models.chat_delete_schemas import ChatDeleteResponse
from src.models.chat_list_schemas import ChatListResponse
from src.models.chat_rename_schemas import ChatRenameRequest, ChatRenameResponse
from src.models.chat_write_schemas import ChatCreateOrUpdateRequest
from src.models.suggestion_schemas import ErrorResponse, SuggestionsResponse
from src.utils.helper_utils import get_or_create_request_id, send_api_response

router = APIRouter()
POSTGRES_BIGINT_MAX = (1 << 63) - 1


@router.get("/")
def index() -> str:
    """Return the root endpoint greeting."""
    return "Congratulations, it's a web app!"


@router.get("/health")
def health() -> dict[str, int | str | None]:
    """Return the current application health response."""
    return {
        "status_code": 200,
        "status_message": "healthy",
        "data": None,
    }


@router.get("/achievements")
async def achievements(database: AsyncSession = Depends(get_db_session)):
    return await get_achievements(database)


@router.get(
    "/api/suggestions",
    response_model=SuggestionsResponse,
    operation_id="getSuggestions",
    tags=["Suggestions"],
    summary="Get Chat suggestions",
    responses={
        400: {"model": ErrorResponse, "description": "Request validation failed"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
)
async def suggestions(
    database: AsyncSession = Depends(get_db_session),
) -> Response:
    """Delegate the global suggestions endpoint to its controller."""
    return await get_suggestions(database)


class ChatListRoute(APIRoute):
    """Validate pagination bounds before FastAPI converts query parameters."""

    def get_route_handler(self) -> Callable[[Request], Awaitable[Response]]:
        original_handler = super().get_route_handler()

        async def route_handler(request: Request) -> Response:
            """Reject invalid or overflowing pagination values."""
            request_id = get_or_create_request_id(request)
            try:
                pagination_values: dict[str, int] = {}
                max_value = str(POSTGRES_BIGINT_MAX)
                for name, default in (("page", "1"), ("limit", "10")):
                    value = request.query_params.get(name, default)
                    if not value.isascii() or not value.isdigit():
                        return send_api_response(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            message="Bad Request",
                            error=f"Invalid {name} parameter.",
                            request_id=request_id,
                        )
                    significant_digits = value.lstrip("0") or "0"
                    if len(significant_digits) > len(max_value) or (
                        len(significant_digits) == len(max_value)
                        and significant_digits > max_value
                    ):
                        return send_api_response(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            message="Bad Request",
                            error=f"Invalid {name} parameter.",
                            request_id=request_id,
                        )
                    pagination_values[name] = int(significant_digits)
                    if pagination_values[name] < 1:
                        return send_api_response(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            message="Bad Request",
                            error=f"Invalid {name} parameter.",
                            request_id=request_id,
                        )
                offset = (pagination_values["page"] - 1) * pagination_values["limit"]
                if offset > POSTGRES_BIGINT_MAX:
                    return send_api_response(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        message="Bad Request",
                        error="Invalid pagination parameter.",
                        request_id=request_id,
                    )
            except (ValueError, OverflowError):
                return send_api_response(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    message="Bad Request",
                    error="Invalid pagination parameter.",
                    request_id=request_id,
                )
            return await original_handler(request)

        return route_handler


async def chats(
    search: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1),
    sort_by: Literal["chat_name", "description", "created_at"] = Query(
        default="created_at"
    ),
    sort_order: Literal["asc", "desc"] = Query(default="desc"),
    founder_id: uuid.UUID = Query(
        ...,
        description="UUID of the active Founder whose Chats should be listed.",
    ),
    database: AsyncSession = Depends(get_db_session),
) -> Response:
    """Delegate the paginated Chat list request to its controller."""
    return await get_chats(
        database=database,
        search=search,
        page=page,
        limit=limit,
        sort_by=sort_by,
        sort_order=sort_order,
        founder_id=founder_id,
    )


router.add_api_route(
    "/api/chats",
    chats,
    methods=["GET"],
    response_model=ChatListResponse,
    operation_id="getChats",
    tags=["Chats"],
    summary="Get Chats",
    responses={
        400: {
            "model": ErrorResponse,
            "description": "Request validation failed",
        },
        404: {
            "model": ErrorResponse,
            "description": "Founder not found or inactive",
        },
        500: {
            "model": ErrorResponse,
            "description": "Internal server error",
        },
    },
    route_class_override=ChatListRoute,
)


async def chat_write(
    payload: ChatCreateOrUpdateRequest,
    database: AsyncSession = Depends(get_db_session),
) -> Response:
    """Delegate Chat creation and update requests to the controller."""
    return await create_or_update_chat(
        database=database,
        request=payload,
    )


router.add_api_route(
    "/api/chats",
    chat_write,
    methods=["POST"],
    response_model=ChatDetailResponse,
    operation_id="createOrUpdateChat",
    tags=["Chats"],
    summary="Create or update a Chat",
    status_code=status.HTTP_201_CREATED,
    responses={
        200: {
            "model": ChatDetailResponse,
            "description": "Existing Chat updated successfully",
        },
        201: {
            "model": ChatDetailResponse,
            "description": "New Chat created successfully",
        },
        400: {
            "model": ErrorResponse,
            "description": "Invalid request",
        },
        404: {
            "model": ErrorResponse,
            "description": "Chat or Founder not found or inactive",
        },
        500: {
            "model": ErrorResponse,
            "description": "Internal server error",
        },
    },
)


async def chat_detail(
    chatId: uuid.UUID,
    founder_id: uuid.UUID = Query(
        ...,
        description="UUID of the active Founder who owns the requested Chat.",
    ),
    database: AsyncSession = Depends(get_db_session),
) -> Response:
    """Delegate the Chat detail request to its controller."""
    return await get_chat_by_id(
        database=database,
        chat_id=chatId,
        founder_id=founder_id,
    )


router.add_api_route(
    "/api/chats/{chatId}",
    chat_detail,
    methods=["GET"],
    response_model=ChatDetailResponse,
    operation_id="getChatById",
    tags=["Chats"],
    summary="Get a Chat by ID",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "Chat or resource not found",
        },
        400: {
            "model": ErrorResponse,
            "description": "Request validation failed",
        },
        500: {
            "model": ErrorResponse,
            "description": "Internal server error",
        },
    },
)


async def chat_rename(
    chatId: uuid.UUID,
    payload: ChatRenameRequest,
    database: AsyncSession = Depends(get_db_session),
) -> Response:
    """Delegate the Chat rename request to its controller."""
    return await rename_chat(
        database=database,
        chat_id=chatId,
        request=payload,
    )


router.add_api_route(
    "/api/chats/{chatId}",
    chat_rename,
    methods=["PATCH"],
    response_model=ChatRenameResponse,
    operation_id="renameChat",
    tags=["Chats"],
    summary="Rename a Chat",
    responses={
        400: {
            "model": ErrorResponse,
            "description": "Invalid request",
        },
        404: {
            "model": ErrorResponse,
            "description": "Chat or Founder not found or inactive",
        },
        500: {
            "model": ErrorResponse,
            "description": "Internal server error",
        },
    },
)


async def chat_delete(
    chatId: uuid.UUID,
    user_id: uuid.UUID = Query(
        ...,
        description="UUID of the active Founder who owns the requested Chat.",
    ),
    database: AsyncSession = Depends(get_db_session),
) -> Response:
    """Delegate the Chat soft-delete request to its controller."""
    return await delete_chat(
        database=database,
        chat_id=chatId,
        user_id=user_id,
    )


router.add_api_route(
    "/api/chats/{chatId}",
    chat_delete,
    methods=["DELETE"],
    response_model=ChatDeleteResponse,
    operation_id="deleteChat",
    tags=["Chats"],
    summary="Soft-delete a Chat",
    responses={
        400: {
            "model": ErrorResponse,
            "description": "Invalid Chat UUID",
        },
        404: {
            "model": ErrorResponse,
            "description": "Chat or Founder not found or inactive",
        },
        500: {
            "model": ErrorResponse,
            "description": "Internal server error",
        },
    },
)

