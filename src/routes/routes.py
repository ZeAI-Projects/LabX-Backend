import uuid

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db_session
from src.controllers.achievements_controller import get_achievements
from src.controllers.auth_controller import (
    forget_password,
    login,
    refresh_token,
    register,
    send_otp,
    verify_otp,
)
from src.controllers.employees_controller import (
    get_employee_detail_by_id,
    get_employee_details,
)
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

router = APIRouter()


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


@router.get("/achievements")
async def achievements(
    database: AsyncSession = Depends(get_db_session),
) -> JSONResponse:
    """Return the achievement list."""
    return await get_achievements(database)


@router.get("/employee-details", response_model=None)
async def employee_details(
    request: Request,
    database: AsyncSession = Depends(get_db_session),
) -> JSONResponse | str:
    """Return employee details matching the request query parameters."""
    return await get_employee_details(request, database)


@router.get("/employee-details/{employee_id}")
async def employee_detail_by_id(
    employee_id: uuid.UUID,
    database: AsyncSession = Depends(get_db_session),
) -> JSONResponse:
    """Return the employee identified by its UUID."""
    return await get_employee_detail_by_id(employee_id, database)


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
    return await register(request=request, database=database)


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
    database: AsyncSession = Depends(get_db_session),
) -> JSONResponse:
    """Send a signup verification OTP through the auth controller."""
    return await send_otp(request=request, database=database)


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
        429: {"model": AuthEnvelope},
        500: {"model": AuthEnvelope},
    },
)
async def forget_account_password(request: Request) -> JSONResponse:
    """Request a password recovery email through the auth controller."""
    return await forget_password(request=request)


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
    return await verify_otp(request=request, database=database)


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
    return await login(request=request, database=database)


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
    return await refresh_token(http_request=request, database=database)
