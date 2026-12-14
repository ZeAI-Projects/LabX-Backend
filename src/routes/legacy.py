"""The five original routes supplied in LabX-Backend-main.zip."""

import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db_session
from src.controllers.achievements_controller import get_achievements
from src.controllers.employees_controller import get_employee_detail_by_id, get_employee_details

router = APIRouter(tags=["Legacy"])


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
