import uuid

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db_session
from src.controller.achievements_controller import get_achievements
from src.controller.controller import get_dashboard
from src.models.schemas import DashboardResponse, ErrorResponse
from src.auth import get_authenticated_user_id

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
    "/api/v1/dashboard",
    response_model=DashboardResponse,
    summary="Get Founder dashboard",
    description="Retrieve Dashboard details for the authenticated Founder.",
    responses={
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
        }
    },
)
async def dashboard(
    user_id: uuid.UUID = Depends(get_authenticated_user_id),
    roadmap_uuid: str | None = None,
    database: AsyncSession = Depends(get_db_session),
) -> JSONResponse:
    """Return the Dashboard response for the authenticated Founder."""
    return await get_dashboard(database, user_id, roadmap_uuid)
