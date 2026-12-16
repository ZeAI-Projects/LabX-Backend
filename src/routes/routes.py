
import uuid

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db_session
from src.auth import get_authenticated_user_id
from src.controllers.achievements_controller import get_achievements
from src.controllers.dashboard_controller import get_dashboard
from src.controllers.daily_quest_controller import (
    get_daily_quests,
    submit_daily_quest,
)
from src.models.dashboard_schemas import DashboardResponse
from src.models.daily_quest_schemas import (
    DailyQuestListResponse,
    DailyQuestCompletionRequest,
    DailyQuestCompletionResponse,
)
from src.models.schemas import ErrorResponse

router = APIRouter()


@router.get("/")
def index() -> str:
    """Return the existing index response."""
    return "Congratulations, it's a web app!"


@router.get("/health")
def health() -> dict[str, int | str | None]:
    """Return the existing health response."""
    return {
        "status_code": 200,
        "status_message": "healthy",
        "data": None,
    }


@router.get("/achievements")
async def achievements(
    database: AsyncSession = Depends(get_db_session),
) -> JSONResponse:
    """Return all achievements using the existing response envelope."""
    return await get_achievements(database)


# --------------------------------------------------
# DAILY QUEST - GET
# --------------------------------------------------

@router.get(
    "/api/v1/daily-quest",
    response_model=DailyQuestListResponse,
    summary="List today's daily quests",
    operation_id="listDailyQuests",
    responses={
        401: {
            "model": ErrorResponse,
            "description": "Authentication is required or invalid.",
        },
        500: {
            "model": ErrorResponse,
            "description": "Unexpected daily quest retrieval error.",
        },
    },
)
async def daily_quests(
    user_id: uuid.UUID = Depends(get_authenticated_user_id),
    database: AsyncSession = Depends(get_db_session),
) -> JSONResponse:
    """List active Daily Quest choices for the authenticated founder."""
    return await get_daily_quests(database, user_id)


# --------------------------------------------------
# DAILY QUEST - POST
# --------------------------------------------------

@router.post(
    "/api/v1/daily-quest",
    response_model=DailyQuestCompletionResponse,
    summary="Submit a daily quest response",
    operation_id="completeDailyQuest",
    responses={
        400: {
            "model": ErrorResponse,
            "description": "Invalid or inactive quest.",
        },
        401: {
            "model": ErrorResponse,
            "description": "Authentication is required or invalid.",
        },
        500: {
            "model": ErrorResponse,
            "description": "Unexpected daily quest submission error.",
        },
    },
)
async def complete_daily_quest(
    request: DailyQuestCompletionRequest,
    user_id: uuid.UUID = Depends(get_authenticated_user_id),
    database: AsyncSession = Depends(get_db_session),
) -> JSONResponse:
    """Submit the authenticated founder's Daily Quest answer."""
    return await submit_daily_quest(database, user_id, request)


# --------------------------------------------------
# DASHBOARD
# --------------------------------------------------

@router.get(
    "/dashboard",
    response_model=DashboardResponse,
    summary="Get Founder dashboard",
    description="Retrieve Dashboard details for the authenticated Founder.",
    responses={
        403: {
            "model": ErrorResponse,
            "description": "The authenticated user is not a Founder.",
        },
        404: {
            "model": ErrorResponse,
            "description": "Dashboard data or the supplied roadmap was not found.",
        },
        405: {
            "model": ErrorResponse,
            "description": "The requested HTTP method is not supported.",
        },
        422: {
            "model": ErrorResponse,
            "description": "The request contains invalid fields.",
        },
        500: {
            "model": ErrorResponse,
            "description": "Unexpected Dashboard retrieval error.",
        },
    },
)
async def dashboard(
    user_id: uuid.UUID = Depends(get_authenticated_user_id),
    roadmap_uuid: str | None = None,
    database: AsyncSession = Depends(get_db_session),
) -> JSONResponse:
    """Return the Dashboard response for the authenticated Founder."""
    return await get_dashboard(database, user_id, roadmap_uuid)


@router.get(
    "/api/v1/dashboard",
    include_in_schema=False,
)
async def dashboard_legacy_alias(
    user_id: uuid.UUID = Depends(get_authenticated_user_id),
    roadmap_uuid: str | None = None,
    database: AsyncSession = Depends(get_db_session),
) -> JSONResponse:
    """Preserve the hidden Dashboard API alias."""
    return await get_dashboard(database, user_id, roadmap_uuid)
