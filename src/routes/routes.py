
from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db_session

from src.controllers.achievements_controller import get_achievements
from src.controllers.dashboard_controller import get_dashboard
from src.controllers.daily_quest_controller import (
    get_daily_quests,
    submit_daily_quest,
)

from src.models.daily_quest_schemas import (
    DailyQuestCompletionRequest,
    DailyQuestCompletionResponse,
    DailyQuestListResponse,
)
from src.models.dashboard_schemas import DashboardResponse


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


# --------------------------------------------------
# DASHBOARD
# --------------------------------------------------

@router.get(
    "/dashboard",
    response_model=DashboardResponse,
)
async def dashboard(
    request: Request,
    database: AsyncSession = Depends(get_db_session),
):
    return await get_dashboard(
        request=request,
        database=database,
    )


# --------------------------------------------------
# DAILY QUEST - GET
# --------------------------------------------------

@router.get(
    "/daily-quest",
    response_model=DailyQuestListResponse,
)
async def daily_quests(
    database: AsyncSession = Depends(get_db_session),
):
    return await get_daily_quests(database)


# --------------------------------------------------
# DAILY QUEST - POST
# --------------------------------------------------

@router.post(
    "/daily-quest",
    response_model=DailyQuestCompletionResponse,
)
async def complete_daily_quest(
    request: DailyQuestCompletionRequest,
    database: AsyncSession = Depends(get_db_session),
):
    return await submit_daily_quest(database, request)
