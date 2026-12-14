import logging

from fastapi import Request, status
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.schemas import LoginRequest, RegisterRequest, VerifyOtpRequest
from src.service import auth_service
from src.utils.helper_utils import send_auth_response
from src.validators.auth_validations import validate_otp, validate_role

logger = logging.getLogger(__name__)


async def register(request: RegisterRequest, database: AsyncSession):
    validation_error = validate_role(request.role)
    if validation_error is not None:
        return send_auth_response(
            status.HTTP_400_BAD_REQUEST,
            "Bad request",
            data=None,
            error=validation_error,
        )
    try:
        data, _, requires_email_confirmation = await auth_service.register(
            database,
            full_name=request.full_name,
            role_id=request.role,
            email=str(request.email),
            password=request.password,
        )
        if requires_email_confirmation:
            return send_auth_response(
                status.HTTP_201_CREATED,
                "Registration successful; email confirmation required",
                data={},
            )
        return send_auth_response(
            status.HTTP_201_CREATED,
            "Registration successful",
            data=data,
        )
    except ValueError as exc:
        logger.warning("Registration rejected: %s", exc)
        return send_auth_response(
            status.HTTP_409_CONFLICT,
            "Conflict",
            data=None,
            error=str(exc),
        )
    except auth_service.SupabaseAuthError as exc:
        logger.error("Supabase registration failed: %s", exc.message)
        return send_auth_response(
            exc.status_code,
            "Registration failed",
            data=None,
            error=exc.message,
        )
    except OperationalError:
        logger.exception("Database unavailable during registration")
        await database.rollback()
        return send_auth_response(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Service unavailable",
            data=None,
            error="Database service unavailable",
        )
    except Exception:
        logger.exception("Unexpected error during registration")
        return send_auth_response(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "Internal server error",
            data=None,
            error="Registration failed",
        )


async def verify_otp(request: VerifyOtpRequest, database: AsyncSession):
    validation_error = validate_otp(request.otp)
    if validation_error is not None:
        return send_auth_response(
            status.HTTP_400_BAD_REQUEST,
            "Bad request",
            data=None,
            error=validation_error,
        )
    try:
        await auth_service.verify_otp(
            database,
            email=str(request.email),
            otp=request.otp,
        )
        return send_auth_response(
            status.HTTP_200_OK,
            "OTP verified successfully",
            data={},
        )
    except ValueError as exc:
        logger.warning("OTP verification rejected: %s", exc)
        return send_auth_response(
            status.HTTP_401_UNAUTHORIZED,
            "Unauthorized",
            data=None,
            error=str(exc),
        )
    except auth_service.SupabaseAuthError as exc:
        logger.error("OTP verification failed: %s", exc.message)
        return send_auth_response(
            exc.status_code,
            "OTP verification failed",
            data=None,
            error=exc.message,
        )
    except Exception:
        logger.exception("Unexpected error during OTP verification")
        return send_auth_response(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "Internal server error",
            data=None,
            error="OTP verification failed",
        )


async def login(request: LoginRequest, database: AsyncSession):
    try:
        data = await auth_service.login(
            database,
            email=str(request.email),
            password=request.password,
        )
        return send_auth_response(
            status.HTTP_200_OK,
            "Login successful",
            data=data,
        )
    except ValueError as exc:
        logger.warning("Login rejected: %s", exc)
        return send_auth_response(
            status.HTTP_403_FORBIDDEN,
            "Forbidden",
            data=None,
            error=str(exc),
        )
    except auth_service.SupabaseAuthError as exc:
        logger.error("Supabase login failed: %s", exc.message)
        return send_auth_response(
            exc.status_code,
            "Unauthorized",
            data=None,
            error=exc.message,
        )
    except Exception:
        logger.exception("Unexpected error during login")
        return send_auth_response(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "Internal server error",
            data=None,
            error="Login failed",
        )


async def refresh_token(http_request: Request, database: AsyncSession):
    authorization = http_request.headers.get("Authorization", "")
    if not authorization.lower().startswith("bearer "):
        return send_auth_response(
            status.HTTP_401_UNAUTHORIZED,
            "Unauthorized",
            data=None,
            error="A Bearer refresh token is required",
        )
    refresh_token_value = authorization.split(" ", 1)[1].strip()
    if not refresh_token_value:
        return send_auth_response(
            status.HTTP_401_UNAUTHORIZED,
            "Unauthorized",
            data=None,
            error="A Bearer refresh token is required",
        )
    try:
        data = await auth_service.refresh_token(
            database,
            refresh_token_value=refresh_token_value,
        )
        return send_auth_response(
            status.HTTP_200_OK,
            "Tokens refreshed successfully",
            data=data,
        )
    except ValueError as exc:
        logger.warning("Token refresh rejected: %s", exc)
        return send_auth_response(
            status.HTTP_401_UNAUTHORIZED,
            "Unauthorized",
            data=None,
            error=str(exc),
        )
    except auth_service.SupabaseAuthError as exc:
        logger.error("Supabase token refresh failed: %s", exc.message)
        return send_auth_response(
            exc.status_code,
            "Unauthorized",
            data=None,
            error=exc.message,
        )
    except Exception:
        logger.exception("Unexpected error during token refresh")
        return send_auth_response(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "Internal server error",
            data=None,
            error="Token refresh failed",
        )
