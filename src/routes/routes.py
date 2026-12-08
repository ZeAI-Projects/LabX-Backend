from typing import Literal

from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import Response
from fastapi.routing import APIRoute
from sqlalchemy.ext.asyncio import AsyncSession

from src.controllers.achievements_controller import get_achievements
from src.controllers.chats_controller import get_chats
from src.controllers.suggestions_controller import get_suggestions
from src.models.chat_list_schemas import ChatListResponse
from src.models.suggestion_schemas import ErrorResponse, SuggestionsResponse
from src.utils.helper_utils import send_api_response
from database import get_db_session

router = APIRouter()


@router.get("/")
def index():
    return "Congratulations, it's a web app!"


@router.get("/health")
def health():
    return {
        "status_code": 200,
        "status_message": "healthy",
        "data": None,
    }


@router.get("/achievements")
async def achievements(database: AsyncSession = Depends(get_db_session)):
    return await get_achievements(database)


@router.get(
    "/suggestions",
    response_model=SuggestionsResponse,
    operation_id="getSuggestions",
    tags=["Suggestions"],
    summary="Get Chat suggestions",
    responses={
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
)
async def suggestions(database: AsyncSession = Depends(get_db_session)):
    return await get_suggestions(database)


class ChatListRoute(APIRoute):
    def get_route_handler(self):
        original_handler = super().get_route_handler()

        async def route_handler(request: Request) -> Response:
            try:
                return await original_handler(request)
            except RequestValidationError:
                return send_api_response(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    message="Validation error",
                    error="Request validation failed.",
                )

        return route_handler


async def chats(
    search: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1),
    sort_by: Literal["chat_name", "description", "created_at"] = Query(
        default="created_at"
    ),
    sort_order: Literal["asc", "desc"] = Query(default="desc"),
    database: AsyncSession = Depends(get_db_session),
):
    return await get_chats(
        database=database,
        search=search,
        page=page,
        limit=limit,
        sort_by=sort_by,
        sort_order=sort_order,
    )


router.add_api_route(
    "/chats",
    chats,
    methods=["GET"],
    response_model=ChatListResponse,
    operation_id="getChats",
    tags=["Chats"],
    summary="Get Chats",
    responses={
        422: {
            "model": ErrorResponse,
            "description": "Request validation failed",
        },
        500: {
            "model": ErrorResponse,
            "description": "Internal server error",
        },
    },
    route_class_override=ChatListRoute,
)

