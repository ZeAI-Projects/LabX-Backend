import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from src.controllers.achievements_controller import get_achievements
from src.controllers.auth_controller import (
    login,
    refresh_token,
    register,
    verify_otp,
)
from src.controllers.employees_controller import get_employee_detail_by_id, get_employee_details
from database import get_db_session
from src.models.schemas import (
    AuthEnvelope,
    LoginResponse,
    LoginRequest,
    RefreshTokenResponse,
    RegisterRequest,
    RegistrationResponse,
    VerifyOtpResponse,
    VerifyOtpRequest,
)

router = APIRouter()


@router.get("/")
def index():
    return "Congratulations, it's a web app!"


@router.get("/health")
def health():
    print("Health check endpoint called")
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


@router.post(
    "/register",
    status_code=201,
    response_model=RegistrationResponse,
    responses={
        400: {"model": AuthEnvelope},
        409: {"model": AuthEnvelope},
        429: {"model": AuthEnvelope},
        500: {"model": AuthEnvelope},
    },
)
async def register_account(
    request: RegisterRequest,
    database: AsyncSession = Depends(get_db_session),
):
    return await register(request, database)


@router.post(
    "/verify-otp",
    response_model=VerifyOtpResponse,
    responses={
        400: {"model": AuthEnvelope},
        401: {"model": AuthEnvelope},
        500: {"model": AuthEnvelope},
    },
)
async def verify_account_otp(
    request: VerifyOtpRequest,
    database: AsyncSession = Depends(get_db_session),
):
    return await verify_otp(request, database)


@router.post(
    "/login",
    response_model=LoginResponse,
    responses={
        400: {"model": AuthEnvelope},
        401: {"model": AuthEnvelope},
        403: {"model": AuthEnvelope},
        429: {"model": AuthEnvelope},
        500: {"model": AuthEnvelope},
    },
)
async def login_account(
    request: LoginRequest,
    database: AsyncSession = Depends(get_db_session),
):
    return await login(request, database)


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
):
    return await refresh_token(request, database)
