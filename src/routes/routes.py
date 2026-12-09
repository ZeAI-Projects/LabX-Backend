import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db_session
from src.controllers.achievements_controller import get_achievements
from src.controllers.employees_controller import get_employee_detail_by_id, get_employee_details
from src.controllers.profiles_controller import get_profile, post_founder_passport, put_profile
from src.models.profile_schemas import (
    ApiResponse,
    ConsolidatedProfileResponse,
    ErrorResponse,
    FounderPassportData,
)

router = APIRouter()

profile_router = APIRouter(prefix="/api/v1")
profile_errors = {
    status: {"model": ErrorResponse} for status in (400, 401, 403, 404, 409, 413, 422, 500, 503)
}


def multipart_schema(name: str, json_parts: list[str]) -> dict:
    """Describe nested JSON parts and binary uploads in generated Swagger."""
    return {
        "requestBody": {
            "required": True,
            "content": {
                "multipart/form-data": {
                    "schema": {"$ref": f"#/components/schemas/{name}"},
                    "encoding": {part: {"contentType": "application/json"} for part in json_parts},
                }
            },
        }
    }


profile_router.add_api_route(
    "/profiles",
    get_profile,
    methods=["GET"],
    tags=["Profile"],
    response_model=ApiResponse[ConsolidatedProfileResponse],
    responses=profile_errors,
    summary="Get Profile and Founder Passport",
)
profile_router.add_api_route(
    "/profiles",
    put_profile,
    methods=["PUT"],
    tags=["Profile"],
    response_model=ApiResponse[ConsolidatedProfileResponse],
    responses=profile_errors,
    summary="Create or update Profile and save Founder Passport draft",
    openapi_extra=multipart_schema("ProfileUpdateRequest", ["profile", "founder_passport"]),
)
profile_router.add_api_route(
    "/founder-passport",
    post_founder_passport,
    methods=["POST"],
    tags=["Founder Passport"],
    status_code=202,
    response_model=ApiResponse[FounderPassportData],
    responses=profile_errors,
    summary="Submit a first-time Founder Passport application",
    openapi_extra=multipart_schema(
        "FounderPassportApplicationRequest", ["passport_details", "submission_details"]
    ),
)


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
