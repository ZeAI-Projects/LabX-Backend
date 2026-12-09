import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from src.controllers.achievements_controller import (
    get_achievement_by_uuid,
    get_achievements,
)
from src.controllers.employees_controller import get_employee_detail_by_id, get_employee_details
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
async def achievements(
    status: str | None = None,
    search: str | None = None,
    category: str | None = None,
    sort: str | None = None,
    page: int = 1,
    limit: int = 10,
    database: AsyncSession = Depends(get_db_session),
):
    return await get_achievements(
        database=database,
        status=status,
        search=search,
        category=category,
        sort=sort,
        page=page,
        limit=limit,
    )


@router.get("/achievements/{achievement_uuid}")
async def achievement_detail(
    achievement_uuid: uuid.UUID,
    database: AsyncSession = Depends(get_db_session),
):
    return await get_achievement_by_uuid(achievement_uuid, database)


@router.get("/employee-details")
async def employee_details(
    request: Request,
    database: AsyncSession = Depends(get_db_session),
):
    return await get_employee_details(request, database)


@router.get("/employee-details/{employee_id}")
async def employee_detail_by_id(
    employee_id: uuid.UUID,
    database: AsyncSession = Depends(get_db_session),
):
    return await get_employee_detail_by_id(employee_id, database)
