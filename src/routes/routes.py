"""All HTTP routes and dependencies for the application APIs."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from database.database import get_db_session
from src.controller import (
    filters_controller,
    leaderboard_controller,
    passports_controller,
    profiles_controller,
)
from src.controller.achievements_controller import get_achievements
from src.controller.employees_controller import get_employee_detail_by_id, get_employee_details
from src.models.common_schemas import ApiResponse, GeneralErrorResponse
from src.models.filter_schemas import FilterQuery, FilterResponse
from src.models.leaderboard_schemas import LeaderboardError, LeaderboardQuery, LeaderboardResponse
from src.models.passport_schemas import FounderPassportActionResult, FounderPassportReadData
from src.models.profile_schemas import ProfileReadData
from src.service.auth_service import AuthenticatedUser, get_current_user
from src.utils.openapi_utils import API_ERRORS, request_body
from src.utils.route_utils import QueryErrorRoute
from src.validators.validator import validate_scalar_parameters

router = APIRouter()
api_router = APIRouter(prefix="/api/v1", route_class=QueryErrorRoute)


def validate_leaderboard_query(request: Request) -> None:
    """Check repeated scalar parameters before resolving identity or database dependencies."""
    validate_scalar_parameters(request.query_params, LeaderboardQuery.model_fields)


def validate_filter_query(request: Request) -> None:
    """Keep Filter's first-error behavior for repeated scalar query parameters."""
    validate_scalar_parameters(request.query_params, FilterQuery.model_fields, first_only=True)


@router.get("/", tags=["Legacy"])
def index():
    return "Congratulations, it's a web app!"


@router.get("/health", tags=["Legacy"])
def health():
    return {
        "status_code": 200,
        "status_message": "healthy",
        "data": None,
    }


@router.get("/achievements", tags=["Legacy"])
async def achievements(database: AsyncSession = Depends(get_db_session)):
    return await get_achievements(database)


@router.get("/employee-details", tags=["Legacy"])
async def employee_details(
    request: Request,
    database: AsyncSession = Depends(get_db_session),
):
    return await get_employee_details(request, database)


@router.get("/employee-details/{employee_id}", tags=["Legacy"])
async def employee_detail_by_id(
    employee_id: uuid.UUID,
    database: AsyncSession = Depends(get_db_session),
):
    return await get_employee_detail_by_id(employee_id, database)


@api_router.get(
    "/profiles",
    response_model=ApiResponse[ProfileReadData],
    responses=API_ERRORS,
    summary="Get own or another founder profile",
    tags=["Profile"],
    operation_id="get_profile_api_v1_profiles_get",
)
async def get_profile(
    request: Request,
    profile_id: uuid.UUID | None = None,
    identity: AuthenticatedUser = Depends(get_current_user),
    database: AsyncSession = Depends(get_db_session),
):
    """Return the owner profile or a redacted public profile."""
    return await profiles_controller.get_profile(request, database, identity, profile_id)


@api_router.put(
    "/profiles",
    response_model=ApiResponse[ProfileReadData],
    responses=API_ERRORS,
    summary="Update the authenticated founder Profile",
    description="ER 1.13 supports display_name and avatar edits. Username and email are "
    "read-only. Fields without ER storage return 422. Passport drafts use POST /founder-passport.",
    openapi_extra=request_body("ProfileMultipartRequest", ["profile"], "ProfileUpdateRequest"),
    tags=["Profile"],
    operation_id="put_profile_api_v1_profiles_put",
)
async def put_profile(
    request: Request,
    identity: AuthenticatedUser = Depends(get_current_user),
    database: AsyncSession = Depends(get_db_session),
):
    """Accept JSON or multipart profile edits; Passport writes have a separate route."""
    return await profiles_controller.put_profile(request, database, identity)


@api_router.get(
    "/founder-passport",
    response_model=ApiResponse[FounderPassportReadData],
    responses=API_ERRORS,
    response_model_exclude_unset=True,
    operation_id="getFounderPassport",
    summary="Get the signed-in founder's Passport and application",
    tags=["Founder Passport"],
)
async def get_founder_passport(
    request: Request,
    identity: AuthenticatedUser = Depends(get_current_user),
    database: AsyncSession = Depends(get_db_session),
):
    """Read the authenticated founder's private application and Passport card."""
    return await passports_controller.get_founder_passport(request, database, identity)


@api_router.post(
    "/founder-passport",
    response_model=ApiResponse[FounderPassportActionResult],
    responses={**API_ERRORS, 202: {"model": ApiResponse[FounderPassportActionResult]}},
    operation_id="saveFounderPassport",
    summary="Save a draft or submit a Founder Passport",
    description="Send type as a plain multipart field. Drafts may be partial. Submissions require "
    "passport_details with legal_name, contact_email, country and founder_story; "
    "submission_details.applicant_confirmation must be true, and at least one new or retained "
    "evidence file is required. Existing draft, pending and rejected records are updated in place. "
    "Approved, issued, revoked or ambiguous historical records return 409.",
    openapi_extra=request_body(
        "FounderPassportApplicationRequest", ["passport_details", "submission_details"]
    ),
    tags=["Founder Passport"],
)
async def post_founder_passport(
    request: Request,
    response: Response,
    identity: AuthenticatedUser = Depends(get_current_user),
    database: AsyncSession = Depends(get_db_session),
):
    """Draft saves return 200; accepted submissions return 202."""
    return await passports_controller.post_founder_passport(request, response, database, identity)


@api_router.get(
    "/leaderboard",
    operation_id="getLeaderboard",
    summary="Get LabX or LabX Pulse founder rankings",
    response_model=LeaderboardResponse,
    openapi_extra={"responses": {"422": None}},
    responses={
        400: {"model": LeaderboardError, "description": "Invalid request or query parameter."},
        401: {"model": LeaderboardError, "description": "Authentication is missing or invalid."},
        500: {"model": LeaderboardError, "description": "Unexpected server error."},
    },
    tags=["Leaderboard"],
    dependencies=[Depends(validate_leaderboard_query)],
)
async def get_leaderboard(
    request: Request,
    query: Annotated[LeaderboardQuery, Query()],
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    database: Annotated[AsyncSession, Depends(get_db_session)],
) -> LeaderboardResponse:
    """Return rankings and, only for an unfiltered request, overview KPIs."""
    return await leaderboard_controller.get_leaderboard(request, database, user, query)


@api_router.get(
    "/filter",
    operation_id="getFilterOptions",
    summary="Get selectable filter and project options",
    response_model=FilterResponse,
    description="Return permitted dropdown choices for Roadmap, Leaderboard, Events and Achievements, "
    "plus shared project/profile selectors. Scope, domain and stage only narrow leaderboard levels. "
    "The interface supplies all/clear choices; dates and search belong to listing requests.",
    openapi_extra={"responses": {"422": None}},
    responses={
        400: {"model": GeneralErrorResponse, "description": "Invalid request or query parameter."},
        401: {"model": GeneralErrorResponse, "description": "Authentication is missing or invalid."},
        500: {"model": GeneralErrorResponse, "description": "Unexpected server error."},
    },
    tags=["Filters"],
    dependencies=[Depends(validate_filter_query)],
)
async def get_filter_options(
    request: Request,
    query: Annotated[FilterQuery, Query()],
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    database: Annotated[AsyncSession, Depends(get_db_session)],
) -> FilterResponse:
    """Return selectable choices for the verified founder."""
    return await filters_controller.get_filter_options(request, database, user, query)


router.include_router(api_router)
