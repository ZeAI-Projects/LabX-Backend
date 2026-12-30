
import uuid
from typing import Literal,Annotated
from collections.abc import Awaitable, Callable

from fastapi import APIRouter, Depends, Query, Request, Response, status
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db_session

# Controllers
from src.controllers.achievements_controller import (
    get_achievement_by_uuid,
    get_achievements,
)
from src.controllers.auth_controller import (
    register,
    login,
    refresh_token,
    send_otp,
    verify_otp,
    forget_password,
)
from src.controllers.chats_controller import (
    CHAT_WRITE_REQUEST_ADAPTER,
    create_or_update_chat,
    delete_chat,
    get_chat_by_id,
    get_chats,
    get_suggestions,
    rename_chat,
)
from src.models.chat_schemas import (
    ChatDeleteResponse,
    ChatDetailResponse,
    ChatListResponse,
    ChatRenameRequest,
    ChatRenameResponse,
    ErrorResponse,
    SuggestionsResponse,
)

from src.controllers.dashboard_controller import get_dashboard
from src.controllers.daily_quest_controller import (
    get_daily_quests,
    submit_daily_quest,
)
from src.controllers import (
    leaderboard_controller,
    passports_controller,
    profiles_controller,
)
from src.controllers.filters_controller import get_filter_options

# Models

from src.models.common_schemas import ApiResponse, GeneralErrorResponse
from src.models.dashboard_schemas import DashboardResponse
from src.models.daily_quest_schemas import (
    DailyQuestCompletionRequest,
    DailyQuestCompletionResponse,
    DailyQuestListResponse,
)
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
from src.models.schemas import (
    AuthEnvelope,
    ForgetPasswordRequest,
    LoginRequest,
    LoginResponse,
    RefreshTokenResponse,
    SendOtpRequest,
    VerifyOtpRequest,
    VerifyOtpResponse,
)

# Authentication
from src.service.auth_service import get_current_user

# Utilities
from src.utils.openapi_utils import (
    API_ERRORS,
    query_parameters,
    request_body,
)
from src.utils.route_utils import QueryErrorRoute
from src.validators.validator import validate_scalar_parameters


POSTGRES_BIGINT_MAX = (1 << 63) - 1

router = APIRouter()

api_router = APIRouter(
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

@router.get("/")
def index() -> str:
    """Return the root welcome message."""
    return "Congratulations, it's a web app!"


@router.get("/health")
def health() -> dict[str, int | str | None]:
    """Return the API health status."""
    return {
        "status_code": 200,
        "status_message": "healthy",
        "data": None,
    }


# --------------------------------------------------
# AUTHENTICATION
# --------------------------------------------------

@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    response_model=None,
    responses={
        400: {"model": AuthEnvelope},
        409: {"model": AuthEnvelope},
        429: {"model": AuthEnvelope},
        500: {"model": AuthEnvelope},
    },
)
async def register_account(
    request: Request,
    database: AsyncSession = Depends(get_db_session),
) -> JSONResponse:
    """Register an account through the auth controller."""
    return await register(
        request=request,
        database=database,
    )


@router.post(
    "/login",
    response_model=LoginResponse,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {
                    "schema": LoginRequest.model_json_schema(),
                },
            },
        },
    },
    responses={
        400: {"model": AuthEnvelope},
        401: {"model": AuthEnvelope},
        403: {"model": AuthEnvelope},
        429: {"model": AuthEnvelope},
        500: {"model": AuthEnvelope},
    },
)
async def login_account(
    request: Request,
    database: AsyncSession = Depends(get_db_session),
) -> JSONResponse:
    """Authenticate an account through the auth controller."""
    return await login(
        request=request,
        database=database,
    )


@router.get(
    "/refresh-token",
    response_model=RefreshTokenResponse,
    responses={
        400: {"model": AuthEnvelope},
        401: {"model": AuthEnvelope},
        500: {"model": AuthEnvelope},
    },
    openapi_extra={
        "security": [
            {"refreshTokenAuth": []},
        ],
    },
)
async def refresh_account_token(
    request: Request,
    database: AsyncSession = Depends(get_db_session),
) -> JSONResponse:
    """Refresh an account session through the auth controller."""
    return await refresh_token(
        http_request=request,
        database=database,
    )


@router.post(
    "/send-otp",
    response_model=AuthEnvelope,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {
                    "schema": SendOtpRequest.model_json_schema(),
                },
            },
        },
    },
    responses={
        400: {"model": AuthEnvelope},
        429: {"model": AuthEnvelope},
        500: {"model": AuthEnvelope},
    },
)
async def send_account_otp(
    request: Request,
) -> JSONResponse:
    """Request a password recovery OTP through the auth controller."""
    return await send_otp(request=request)


@router.post(
    "/verify-otp",
    response_model=VerifyOtpResponse,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {
                    "schema": VerifyOtpRequest.model_json_schema(),
                },
            },
        },
    },
    responses={
        400: {"model": AuthEnvelope},
        401: {"model": AuthEnvelope},
        429: {"model": AuthEnvelope},
        500: {"model": AuthEnvelope},
    },
)
async def verify_account_otp(
    request: Request,
    database: AsyncSession = Depends(get_db_session),
) -> JSONResponse:
    """Verify an account OTP through the auth controller."""
    return await verify_otp(
        request=request,
        database=database,
    )


@router.post(
    "/forget-password",
    response_model=AuthEnvelope,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {
                    "schema": ForgetPasswordRequest.model_json_schema(),
                },
            },
        },
    },
    responses={
        400: {"model": AuthEnvelope},
        401: {"model": AuthEnvelope},
        429: {"model": AuthEnvelope},
        500: {"model": AuthEnvelope},
    },
)
async def forget_account_password(
    request: Request,
) -> JSONResponse:
    """Verify a recovery OTP and update the account password."""
    return await forget_password(request=request)


# --------------------------------------------------
# PROFILE
# --------------------------------------------------

@api_router.get(
    "/profiles",
    response_model=ApiResponse[ProfileReadData],
    responses=API_ERRORS,
    summary="Get the authenticated founder profile",
    tags=["Profile"],
    operation_id="get_profile_api_v1_profiles_get",
    openapi_extra={"security": [{"bearerAuth": []}]},
)
async def get_profile(
    request: Request,
    user_id: uuid.UUID = Depends(get_current_user),
    database: AsyncSession = Depends(get_db_session),
):
    """Return the authenticated founder's profile."""

    return await profiles_controller.get_profile(
        request,
        database,
        user_id,
    )


@api_router.get(
    "/profiles/{profile_id}",
    response_model=ApiResponse[ProfileReadData],
    responses=API_ERRORS,
    summary="Get a public founder profile",
    tags=["Profile"],
    operation_id="get_public_profile_api_v1_profiles_profile_id_get",
    openapi_extra={"security": [{"bearerAuth": []}]},
)
async def get_public_profile(
    request: Request,
    profile_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user),
    database: AsyncSession = Depends(get_db_session),
):
    """Return a founder's redacted public profile."""

    return await profiles_controller.get_profile(
        request,
        database,
        user_id,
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
    openapi_extra={
        **request_body(
            "ProfileMultipartRequest",
            ["profile"],
            "ProfileUpdateRequest",
        ),
        "security": [{"bearerAuth": []}],
    },
    tags=["Profile"],
    operation_id="put_profile_api_v1_profiles_put",
)
async def put_profile(
    request: Request,
    user_id: uuid.UUID = Depends(get_current_user),
    database: AsyncSession = Depends(get_db_session),
):
    """Accept JSON or multipart profile edits."""

    return await profiles_controller.put_profile(
        request,
        database,
        user_id,
    )


# --------------------------------------------------
# FOUNDER PASSPORT
# --------------------------------------------------

@api_router.get(
    "/founder-passport",
    response_model=ApiResponse[FounderPassportReadData],
    responses=API_ERRORS,
    response_model_exclude_unset=True,
    operation_id="getFounderPassport",
    summary="Get the founder's Passport and application",
    tags=["Founder Passport"],
    openapi_extra={"security": [{"bearerAuth": []}]},
)
async def get_founder_passport(
    request: Request,
    user_id: uuid.UUID = Depends(get_current_user),
    database: AsyncSession = Depends(get_db_session),
):
    """
    Retrieve Passport information, application details,
    linked projects and application timeline.
    """

    return await passports_controller.get_founder_passport(
        request=request,
        database=database,
        user_id=user_id,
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
    openapi_extra={
        **request_body(
            "FounderPassportApplicationRequest",
            ["passport_details", "submission_details"],
        ),
        "security": [{"bearerAuth": []}],
    },
    tags=["Founder Passport"],
)
async def post_founder_passport(
    request: Request,
    response: Response,
    user_id: uuid.UUID = Depends(get_current_user),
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
        user_id=user_id,
    )


# --------------------------------------------------
# LEADERBOARD
# --------------------------------------------------

@api_router.get(
    "/leaderboard",
    operation_id="getLeaderboard",
    summary="Get LabX or LabX Pulse founder rankings",
    response_model=LeaderboardResponse,
    openapi_extra={
        "security": [{"bearerAuth": []}],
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
    user_id: uuid.UUID = Depends(get_current_user),
    database: Annotated[
        AsyncSession,
        Depends(get_db_session),
    ] = None,
) -> LeaderboardResponse:
    """Return rankings and overview KPIs for the authenticated founder."""

    return await leaderboard_controller.get_leaderboard(
        request=request,
        database=database,
        query=query,
        user_id=user_id,
    )


# --------------------------------------------------
# ACHIEVEMENTS
# --------------------------------------------------

@router.get(
    "/achievements",
    openapi_extra={"security": [{"bearerAuth": []}]},
)
async def achievements(
    status: str | None = None,
    search: str | None = None,
    category: str | None = None,
    sort: str | None = None,
    page: int = 1,
    limit: int = 10,
    user_id: uuid.UUID = Depends(get_current_user),
    database: AsyncSession = Depends(get_db_session),
):
    """Retrieve achievements for the authenticated founder."""

    return await get_achievements(
        database=database,
        status=status,
        search=search,
        category=category,
        sort=sort,
        page=page,
        limit=limit,
        user_id=user_id,
    )


@router.get(
    "/achievements/{achievement_uuid}",
    openapi_extra={"security": [{"bearerAuth": []}]},
)
async def achievement_detail(
    achievement_uuid: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user),
    database: AsyncSession = Depends(get_db_session),
):
    """Retrieve an achievement by UUID."""

    return await get_achievement_by_uuid(
        achievement_uuid,
        database,
        user_id=user_id,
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
        "security": [{"bearerAuth": []}],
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
    database: AsyncSession = Depends(get_db_session),
    user_id: uuid.UUID = Depends(get_current_user),
) -> FilterResponse:
    """Return filter options for the authenticated user."""

    return await get_filter_options(
        request=request,
        database=database,
        user_id=user_id,
    )


# --------------------------------------------------
# DASHBOARD
# --------------------------------------------------

@api_router.get(
    "/dashboard",
    response_model=DashboardResponse,
    responses={
        400: {"model": GeneralErrorResponse},
        401: {"model": GeneralErrorResponse},
        403: {"model": GeneralErrorResponse},
        404: {"model": GeneralErrorResponse},
        500: {"model": GeneralErrorResponse},
        503: {"model": GeneralErrorResponse},
    },
    tags=["Dashboard"],
    openapi_extra={"security": [{"bearerAuth": []}]},
)
async def dashboard_endpoint(
    request: Request,
    user_id: uuid.UUID = Depends(get_current_user),
    database: AsyncSession = Depends(get_db_session),
) -> JSONResponse:
    """Retrieve the authenticated founder's dashboard."""

    return await get_dashboard(
        request=request,
        database=database,
        user_id=user_id,
    )


# --------------------------------------------------
# DAILY QUEST
# --------------------------------------------------

@api_router.get(
    "/daily-quest",
    response_model=DailyQuestListResponse,
    responses=API_ERRORS,
    tags=["Daily Quest"],
    openapi_extra={"security": [{"bearerAuth": []}]},
)
async def daily_quest_list_endpoint(
    user_id: uuid.UUID = Depends(get_current_user),
    database: AsyncSession = Depends(get_db_session),
) -> JSONResponse:
    """Retrieve active Daily Quests."""

    return await get_daily_quests(
        database=database,
        user_id=user_id,
    )


@api_router.post(
    "/daily-quest",
    response_model=DailyQuestCompletionResponse,
    responses=API_ERRORS,
    tags=["Daily Quest"],
    openapi_extra={"security": [{"bearerAuth": []}]},
)
async def daily_quest_submit_endpoint(
    request: DailyQuestCompletionRequest,
    user_id: uuid.UUID = Depends(get_current_user),
    database: AsyncSession = Depends(get_db_session),
) -> JSONResponse:
    """Submit an authenticated founder's Daily Quest response."""

    return await submit_daily_quest(
        database=database,
        user_id=user_id,
        request=request,
    )

    )

@router.get(
    "/suggestions",
    response_model=SuggestionsResponse,
    operation_id="getSuggestions",
    tags=["Suggestions"],
    summary="Get Chat suggestions",
    responses={
        400: {"model": ErrorResponse, "description": "Request validation failed"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
)
async def suggestions(
    request: Request,
    database: AsyncSession = Depends(get_db_session),
) -> Response:
    """Delegate the global suggestions endpoint to its controller."""
    return await get_suggestions(request, database)


@router.get(
    "/chats",
    response_model=ChatListResponse,
    operation_id="getChats",
    tags=["Chats"],
    summary="Get Chats",
    responses={
        400: {
            "model": ErrorResponse,
            "description": "Request validation failed",
        },
        404: {
            "model": ErrorResponse,
            "description": "User not found or inactive",
        },
        500: {
            "model": ErrorResponse,
            "description": "Internal server error",
        },
    },
)
async def chats(
    request: Request,
    search: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1),
    sort_by: Literal["chat_name", "description", "created_at"] = Query(
        default="created_at"
    ),
    sort_order: Literal["asc", "desc"] = Query(default="desc"),
    database: AsyncSession = Depends(get_db_session),
) -> Response:
    """Delegate the paginated Chat list request to its controller."""
    return await get_chats(
        request=request,
        database=database,
        search=search,
        page=page,
        limit=limit,
        sort_by=sort_by,
        sort_order=sort_order,
    )


@router.post(
    "/chats",
    response_model=ChatDetailResponse,
    operation_id="createOrUpdateChat",
    tags=["Chats"],
    summary="Create or update a Chat",
    status_code=status.HTTP_201_CREATED,
    responses={
        200: {
            "model": ChatDetailResponse,
            "description": "Existing Chat updated successfully",
        },
        201: {
            "model": ChatDetailResponse,
            "description": "New Chat created successfully",
        },
        400: {
            "model": ErrorResponse,
            "description": "Invalid request",
        },
        404: {
            "model": ErrorResponse,
            "description": "Chat or user not found or inactive",
        },
        500: {
            "model": ErrorResponse,
            "description": "Internal server error",
        },
    },
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {
                    "schema": CHAT_WRITE_REQUEST_ADAPTER.json_schema(),
                },
            },
        },
    },
)
async def chat_write(
    request: Request,
    response: Response,
    database: AsyncSession = Depends(get_db_session),
) -> Response:
    """Delegate Chat creation and update requests to the controller."""
    return await create_or_update_chat(
        request=request,
        database=database,
        response=response,
    )


@router.get(
    "/chats/{chat_id}",
    response_model=ChatDetailResponse,
    operation_id="getChatById",
    tags=["Chats"],
    summary="Get a Chat by ID",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "Chat or resource not found",
        },
        400: {
            "model": ErrorResponse,
            "description": "Request validation failed",
        },
        500: {
            "model": ErrorResponse,
            "description": "Internal server error",
        },
    },
)
async def chat_detail(
    request: Request,
    chat_id: uuid.UUID,
    database: AsyncSession = Depends(get_db_session),
) -> Response:
    """Delegate the Chat detail request to its controller."""
    return await get_chat_by_id(
        request=request,
        database=database,
        chat_id=chat_id,
    )


@router.patch(
    "/chats/{chat_id}",
    response_model=ChatRenameResponse,
    operation_id="renameChat",
    tags=["Chats"],
    summary="Rename a Chat",
    responses={
        400: {
            "model": ErrorResponse,
            "description": "Invalid request",
        },
        404: {
            "model": ErrorResponse,
            "description": "Chat or user not found or inactive",
        },
        500: {
            "model": ErrorResponse,
            "description": "Internal server error",
        },
    },
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {
                    "schema": ChatRenameRequest.model_json_schema(),
                },
            },
        },
    },
)
async def chat_rename(
    request: Request,
    chat_id: uuid.UUID,
    database: AsyncSession = Depends(get_db_session),
) -> Response:
    """Delegate the Chat rename request to its controller."""
    return await rename_chat(
        request=request,
        database=database,
        chat_id=chat_id,
    )


@router.delete(
    "/chats/{chat_id}",
    response_model=ChatDeleteResponse,
    operation_id="deleteChat",
    tags=["Chats"],
    summary="Soft-delete a Chat",
    responses={
        400: {
            "model": ErrorResponse,
            "description": "Invalid Chat UUID",
        },
        404: {
            "model": ErrorResponse,
            "description": "Chat or user not found or inactive",
        },
        500: {
            "model": ErrorResponse,
            "description": "Internal server error",
        },
    },
)
async def chat_delete(
    request: Request,
    chat_id: uuid.UUID,
    database: AsyncSession = Depends(get_db_session),
) -> Response:
    """Delegate the Chat soft-delete request to its controller."""
    return await delete_chat(
        request=request,
        database=database,
        chat_id=chat_id,
    )


router.include_router(api_router)
