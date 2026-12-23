
"""All HTTP routes and dependencies for the application APIs."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from database.database import get_db_session
from src.controller import (
    leaderboard_controller,
    passports_controller,
    profiles_controller,
)
from src.controller.achievements_controller import get_achievements
from src.controller.employees_controller import (
    get_employee_detail_by_id,
    get_employee_details,
)
from src.controller.filters_controller import get_filter_options
from src.models.common_schemas import ApiResponse, GeneralErrorResponse
from src.models.filter_schemas import FilterQuery, FilterResponse
from src.models.leaderboard_schemas import (
    LeaderboardError,
    LeaderboardQuery,
    LeaderboardResponse,
)
from src.models.passport_schemas import (
    FounderPassportActionResult,
    FounderPassportReadData,
)
from src.models.profile_schemas import ProfileReadData
from src.service.auth_service import (
    AuthenticatedUser,
    get_current_user,
)
from src.utils.openapi_utils import (
    API_ERRORS,
    query_parameters,
    request_body,
)
from src.utils.route_utils import QueryErrorRoute
from src.validators.validator import validate_scalar_parameters


router = APIRouter()

api_router = APIRouter(
    prefix="/api/v1",
    route_class=QueryErrorRoute,
)


# --------------------------------------------------
# VALIDATION
# --------------------------------------------------

def validate_leaderboard_query(request: Request) -> None:
    """Validate repeated scalar leaderboard parameters."""

    validate_scalar_parameters(
        request.query_params,
        LeaderboardQuery.model_fields,
    )


# --------------------------------------------------
# LEGACY ROUTES
# --------------------------------------------------

@router.get(
    "/",
    tags=["Legacy"],
)
def index():
    return "Congratulations, it's a web app!"


@router.get(
    "/health",
    tags=["Legacy"],
)
def health():
    return {
        "status_code": 200,
        "status_message": "healthy",
        "data": None,
    }


@router.get(
    "/achievements",
    tags=["Legacy"],
)
async def achievements(
    database: AsyncSession = Depends(get_db_session),
):
    return await get_achievements(database)


@router.get(
    "/employee-details",
    tags=["Legacy"],
)
async def employee_details(
    request: Request,
    database: AsyncSession = Depends(get_db_session),
):
    return await get_employee_details(
        request,
        database,
    )


@router.get(
    "/employee-details/{employee_id}",
    tags=["Legacy"],
)
async def employee_detail_by_id(
    employee_id: uuid.UUID,
    database: AsyncSession = Depends(get_db_session),
):
    return await get_employee_detail_by_id(
        employee_id,
        database,
    )


# --------------------------------------------------
# PROFILE
# --------------------------------------------------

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

    return await profiles_controller.get_profile(
        request,
        database,
        identity,
        profile_id,
    )


@api_router.put(
    "/profiles",
    response_model=ApiResponse[ProfileReadData],
    responses=API_ERRORS,
    summary="Update the authenticated founder Profile",
    description=(
        "ER 1.13 supports display_name and avatar edits. "
        "Username and email are read-only. "
        "Fields without ER storage return 422. "
        "Passport drafts use POST /founder-passport."
    ),
    openapi_extra=request_body(
        "ProfileMultipartRequest",
        ["profile"],
        "ProfileUpdateRequest",
    ),
    tags=["Profile"],
    operation_id="put_profile_api_v1_profiles_put",
)
async def put_profile(
    request: Request,
    identity: AuthenticatedUser = Depends(get_current_user),
    database: AsyncSession = Depends(get_db_session),
):
    """Accept JSON or multipart profile edits."""

    return await profiles_controller.put_profile(
        request,
        database,
        identity,
    )


# --------------------------------------------------
# FOUNDER PASSPORT
# --------------------------------------------------
# TEMPORARY LOCAL TESTING:
# Authentication is handled by the mock identity inside
# passports_controller.py.
#
# Remove this bypass when switching back to real authentication.
# --------------------------------------------------

@api_router.get(
    "/founder-passport",
    response_model=ApiResponse[FounderPassportReadData],
    responses=API_ERRORS,
    response_model_exclude_unset=True,
    operation_id="getFounderPassport",
    summary="Get the founder's Passport and application",
    tags=["Founder Passport"],
)
async def get_founder_passport(
    request: Request,
    database: AsyncSession = Depends(get_db_session),
):
    """
    Retrieve Passport information, application details,
    linked projects and application timeline.
    """

    return await passports_controller.get_founder_passport(
        request=request,
        database=database,
    )


@api_router.post(
    "/founder-passport",
    response_model=ApiResponse[FounderPassportActionResult],
    responses={
        **API_ERRORS,
        202: {
            "model": ApiResponse[FounderPassportActionResult],
        },
    },
    operation_id="saveFounderPassport",
    summary="Save a draft or submit a Founder Passport",
    description=(
        "Send type as a plain multipart field. "
        "Drafts may be partial. "
        "Submissions require passport_details with legal_name, "
        "contact_email, country and founder_story; "
        "submission_details.applicant_confirmation must be true, "
        "and at least one new or retained evidence file is required. "
        "Existing draft, pending and rejected records are updated in place. "
        "Approved, issued, revoked or ambiguous historical records return 409."
    ),
    openapi_extra=request_body(
        "FounderPassportApplicationRequest",
        ["passport_details", "submission_details"],
    ),
    tags=["Founder Passport"],
)
async def post_founder_passport(
    request: Request,
    response: Response,
    database: AsyncSession = Depends(get_db_session),
):
    """
    Save a Founder Passport draft or submit an application.

    Draft applications return HTTP 200.
    Submitted applications return HTTP 202.
    """

    return await passports_controller.post_founder_passport(
        request=request,
        response=response,
        database=database,
    )


# --------------------------------------------------
# LEADERBOARD
# --------------------------------------------------
# TEMPORARY LOCAL TESTING:
# Authentication is handled by the mock identity inside
# leaderboard_controller.py.
#
# Restore Depends(get_current_user) when enabling real
# authentication for the Leaderboard endpoint.
# --------------------------------------------------

@api_router.get(
    "/leaderboard",
    operation_id="getLeaderboard",
    summary="Get LabX or LabX Pulse founder rankings",
    response_model=LeaderboardResponse,
    openapi_extra={
        "responses": {
            "422": None,
        },
    },
    responses={
        400: {
            "model": LeaderboardError,
            "description": "Invalid request or query parameter.",
        },
        401: {
            "model": LeaderboardError,
            "description": "Authentication is missing or invalid.",
        },
        500: {
            "model": LeaderboardError,
            "description": "Unexpected server error.",
        },
    },
    tags=["Leaderboard"],
    dependencies=[
        Depends(validate_leaderboard_query),
    ],
)
async def get_leaderboard(
    request: Request,
    query: Annotated[LeaderboardQuery, Query()],
    database: Annotated[
        AsyncSession,
        Depends(get_db_session),
    ],
) -> LeaderboardResponse:
    """Return rankings and overview KPIs."""

    return await leaderboard_controller.get_leaderboard(
        request,
        database,
        query,
    )


# --------------------------------------------------
# FILTER OPTIONS
# --------------------------------------------------

@api_router.get(
    "/filter",
    operation_id="getFilterOptions",
    summary="Get selectable filter and project options",
    response_model=FilterResponse,
    openapi_extra={
        "parameters": query_parameters(FilterQuery),
        "responses": {
            "422": None,
        },
    },
    responses={
        400: {
            "model": GeneralErrorResponse,
        },
        401: {
            "model": GeneralErrorResponse,
        },
        500: {
            "model": GeneralErrorResponse,
        },
    },
    tags=["Filters"],
)
async def filter_options(
    request: Request,
    user: AuthenticatedUser = Depends(get_current_user),
    database: AsyncSession = Depends(get_db_session),
) -> FilterResponse:
    """Return filter options through the filter controller."""

    return await get_filter_options(
        request=request,
        database=database,
        user=user,
    )


# --------------------------------------------------
# REGISTER API ROUTES
# --------------------------------------------------

router.include_router(api_router)
