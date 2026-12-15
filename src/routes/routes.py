import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from src.controllers.achievements_controller import get_achievements
from src.controllers.employees_controller import get_employee_detail_by_id, get_employee_details
from src.controllers.events_controller import (
    get_event_details,
    list_events,
    register_event,
    update_saved_event,
)
from database import get_db_session
from src.utils.auth import get_authenticated_labx_user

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


@router.post("/api/v1/events")
async def events(
    request: Request,
    database: AsyncSession = Depends(get_db_session),
    user_uuid: uuid.UUID = Depends(get_authenticated_labx_user),
):
    return await list_events(request, database, user_uuid)


@router.get("/api/v1/events/{event_uuid}")
async def event_details(
    event_uuid: uuid.UUID,
    database: AsyncSession = Depends(get_db_session),
    user_uuid: uuid.UUID = Depends(get_authenticated_labx_user),
):
    return await get_event_details(event_uuid, database, user_uuid)


@router.post("/api/v1/events/registrations")
async def events_registration(
    request: Request,
    database: AsyncSession = Depends(get_db_session),
    user_uuid: uuid.UUID = Depends(get_authenticated_labx_user),
):
    return await register_event(request, database, user_uuid)


@router.patch("/api/v1/events/saved")
async def events_saved(
    request: Request,
    database: AsyncSession = Depends(get_db_session),
    user_uuid: uuid.UUID = Depends(get_authenticated_labx_user),
):
    return await update_saved_event(request, database, user_uuid)
