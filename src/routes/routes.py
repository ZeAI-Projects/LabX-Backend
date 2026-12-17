import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from src.controllers.achievements_controller import get_achievements
from src.controllers.events_controller import (
    get_event_details,
    list_events,
    register_event,
    update_saved_event,
)
from database import get_db_session
from src.models.events_schemas import (
    EventsEventListRequest,
    EventsRegistrationRequest,
    EventsSavedRequest,
    openapi_request_body,
)

router = APIRouter()
api_v1_router = APIRouter()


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


@api_v1_router.post(
    "/events",
    openapi_extra=openapi_request_body(EventsEventListRequest),
)
async def events(
    request: Request,
    database: AsyncSession = Depends(get_db_session),
):
    return await list_events(request, database)


@api_v1_router.get("/events/{event_uuid}")
async def event_details(
    event_uuid: uuid.UUID,
    database: AsyncSession = Depends(get_db_session),
):
    return await get_event_details(event_uuid, database)


@api_v1_router.post(
    "/events/registrations",
    openapi_extra=openapi_request_body(EventsRegistrationRequest),
)
async def events_registration(
    request: Request,
    database: AsyncSession = Depends(get_db_session),
):
    return await register_event(request, database)


@api_v1_router.patch(
    "/events/saved",
    openapi_extra=openapi_request_body(EventsSavedRequest),
)
async def events_saved(
    request: Request,
    database: AsyncSession = Depends(get_db_session),
):
    return await update_saved_event(request, database)
