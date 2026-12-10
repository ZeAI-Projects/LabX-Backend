from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db_session
from src.controller.achievements_controller import get_achievements
from src.controller.controller import get_dashboard
from src.models.schemas import DashboardResponse, ErrorResponse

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
    description=(
        "Retrieve the Dashboard for the Founder identified by the optional "
        "x-user-id header. Missing or invalid header values retain the "
        "existing empty-Dashboard response behavior."
    ),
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
    openapi_extra={
        "parameters": [
            {
                "name": "x-user-id",
                "in": "header",
                "required": False,
                "description": "Founder UUID used to select Dashboard data.",
                "schema": {"type": "string", "format": "uuid"},
            }
        ]
    },
)
async def dashboard(
    request: Request,
    database: AsyncSession = Depends(get_db_session),
) -> JSONResponse:
    """Return the Dashboard response for the requested Founder."""
    return await get_dashboard(request, database)
