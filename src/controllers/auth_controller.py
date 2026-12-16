import logging
from json import JSONDecodeError
from typing import TypeVar

from fastapi import Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.schemas import (
    ForgetPasswordRequest,
    LoginRequest,
    SendOtpRequest,
    VerifyOtpRequest,
    VerifyRecoverOtpRequest,
)
from src.service import auth_service
from src.utils.helper_utils import send_auth_response, verify_jwt
from src.validators.auth_validations import validate_registration

logger = logging.getLogger(__name__)
RequestSchema = TypeVar("RequestSchema", bound=BaseModel)


async def read_json_body(
    request: Request,
) -> tuple[object | None, str | None]:
    """Read a JSON request body, returning a client-facing parse error if invalid."""
    try:
        return await request.json(), None
    except (JSONDecodeError, UnicodeDecodeError):
        return None, "Request body must contain valid JSON"


def validate_request_model(
    payload: object,
    schema: type[RequestSchema],
) -> tuple[RequestSchema | None, str | None]:
    """Validate a parsed request body against its Pydantic schema."""
    try:
        return schema.model_validate(payload), None
    except ValidationError as exc:
        errors = exc.errors(include_input=False)
        details = "; ".join(
            f"{'.'.join(str(part) for part in error['loc'])}: {error['msg']}"
            for error in errors
        )
        return None, details or "Request body is invalid"


async def register(
    request: Request,
    database: AsyncSession,
) -> JSONResponse:
    """Register a user and return a consistent JSON response."""
    try:
        request_payload, parse_error = await read_json_body(request)
        if parse_error is not None:
            return send_auth_response(
                status.HTTP_400_BAD_REQUEST,
                "Bad request",
                data=None,
                error=parse_error,
            )
        payload = validate_registration(request_payload)
        if isinstance(payload, str):
            return send_auth_response(
                status.HTTP_400_BAD_REQUEST,
                "Bad request",
                data=None,
                error=payload,
            )
        full_name, role, email, password = (
            payload["full_name"],
            payload["role"],
            payload["email"],
            payload["password"],
        )
        data = await auth_service.register(
            database,
            full_name=full_name,
            role=role,
            email=email,
            password=password,
        )
        return send_auth_response(
            status.HTTP_201_CREATED,
            "Registration successful",
            data=data,
        )
    except auth_service.EmailAlreadyRegisteredError as exc:
        logger.warning("Registration rejected: %s", exc)
        return send_auth_response(
            status.HTTP_409_CONFLICT,
            "Conflict",
            data=None,
            error=str(exc),
        )
    except auth_service.SupabaseAuthError as exc:
        logger.warning("Supabase registration failed: %s", exc.message)
        status_code = (
            status.HTTP_429_TOO_MANY_REQUESTS
            if exc.status_code == status.HTTP_429_TOO_MANY_REQUESTS
            else status.HTTP_500_INTERNAL_SERVER_ERROR
        )
        return send_auth_response(
            status_code,
            "Registration failed",
            data=None,
            error=exc.message,
        )
    except Exception:
        logger.exception("Registration failed")
        return send_auth_response(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "Internal server error",
            data=None,
            error="Registration failed",
        )


async def verify_otp(
    request: Request,
    database: AsyncSession,
) -> JSONResponse:
    """Verify a user's email OTP and return a consistent JSON response."""
    try:
        request_payload, parse_error = await read_json_body(request)
        if parse_error is not None:
            return send_auth_response(
                status.HTTP_400_BAD_REQUEST,
                "Bad request",
                data=None,
                error=parse_error,
            )
        payload, validation_error = validate_request_model(
            request_payload,
            VerifyOtpRequest,
        )
        if payload is None:
            return send_auth_response(
                status.HTTP_400_BAD_REQUEST,
                "Bad request",
                data=None,
                error=validation_error,
            )
        await auth_service.verify_otp(
            database,
            email=str(payload.email),
            otp=payload.otp,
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
        if exc.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
            status_code = status.HTTP_429_TOO_MANY_REQUESTS
        elif exc.status_code < status.HTTP_500_INTERNAL_SERVER_ERROR:
            status_code = status.HTTP_401_UNAUTHORIZED
        else:
            status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
        return send_auth_response(
            status_code,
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


async def send_otp(
    request: Request,
    database: AsyncSession,
) -> JSONResponse:
    """Send a signup verification OTP and return a consistent response."""
    try:
        request_payload, parse_error = await read_json_body(request)
        if parse_error is not None:
            return send_auth_response(
                status.HTTP_400_BAD_REQUEST,
                "Bad request",
                data=None,
                error=parse_error,
            )
        payload, validation_error = validate_request_model(
            request_payload,
            SendOtpRequest,
        )
        if payload is None:
            return send_auth_response(
                status.HTTP_400_BAD_REQUEST,
                "Bad request",
                data=None,
                error=validation_error,
            )
        await auth_service.send_otp(
            database,
            email=str(payload.email),
        )
        return send_auth_response(
            status.HTTP_200_OK,
            "OTP sent successfully",
            data={},
        )
    except ValueError as exc:
        logger.warning("Signup OTP request rejected: %s", exc)
        return send_auth_response(
            status.HTTP_400_BAD_REQUEST,
            "Bad request",
            data=None,
            error=str(exc),
        )
    except auth_service.SupabaseAuthError as exc:
        logger.warning("Supabase signup OTP request failed: %s", exc.message)
        if exc.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
            status_code = status.HTTP_429_TOO_MANY_REQUESTS
        elif exc.status_code < status.HTTP_500_INTERNAL_SERVER_ERROR:
            status_code = status.HTTP_400_BAD_REQUEST
        else:
            status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
        return send_auth_response(
            status_code,
            "OTP sending failed",
            data=None,
            error=exc.message,
        )
    except Exception:
        logger.exception("Unexpected error while sending signup OTP")
        return send_auth_response(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "Internal server error",
            data=None,
            error="OTP sending failed",
        )


async def forget_password(request: Request) -> JSONResponse:
    """Request a password recovery OTP and return a consistent response."""
    try:
        request_payload, parse_error = await read_json_body(request)
        if parse_error is not None:
            return send_auth_response(
                status.HTTP_400_BAD_REQUEST,
                "Bad request",
                data=None,
                error=parse_error,
            )
        payload, validation_error = validate_request_model(
            request_payload,
            ForgetPasswordRequest,
        )
        if payload is None:
            return send_auth_response(
                status.HTTP_400_BAD_REQUEST,
                "Bad request",
                data=None,
                error=validation_error,
            )
        await auth_service.forget_password(email=str(payload.email))
        return send_auth_response(
            status.HTTP_200_OK,
            "Password recovery request accepted",
            data={},
        )
    except auth_service.SupabaseAuthError as exc:
        logger.warning("Supabase password recovery request failed: %s", exc.message)
        if exc.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
            status_code = status.HTTP_429_TOO_MANY_REQUESTS
        elif exc.status_code < status.HTTP_500_INTERNAL_SERVER_ERROR:
            status_code = status.HTTP_400_BAD_REQUEST
        else:
            status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
        return send_auth_response(
            status_code,
            "Password recovery request failed",
            data=None,
            error=exc.message,
        )
    except Exception:
        logger.exception("Unexpected error during password recovery request")
        return send_auth_response(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "Internal server error",
            data=None,
            error="Password recovery request failed",
        )


async def verify_recover_otp(
    request: Request,
    database: AsyncSession,
) -> JSONResponse:
    """Verify a recovery OTP and reset the password without returning a token."""
    try:
        request_payload, parse_error = await read_json_body(request)
        if parse_error is not None:
            return send_auth_response(
                status.HTTP_400_BAD_REQUEST,
                "Bad request",
                data=None,
                error=parse_error,
            )
        payload, validation_error = validate_request_model(
            request_payload,
            VerifyRecoverOtpRequest,
        )
        if payload is None:
            return send_auth_response(
                status.HTTP_400_BAD_REQUEST,
                "Bad request",
                data=None,
                error=validation_error,
            )
        await auth_service.verify_recover_otp(
            database,
            email=str(payload.email),
            otp=payload.otp,
            password=payload.password,
        )
        return send_auth_response(
            status.HTTP_200_OK,
            "Password recovery successful",
            data={},
        )
    except ValueError as exc:
        logger.warning("Password recovery rejected: %s", exc)
        return send_auth_response(
            status.HTTP_401_UNAUTHORIZED,
            "Unauthorized",
            data=None,
            error=str(exc),
        )
    except auth_service.SupabaseAuthError as exc:
        logger.warning("Supabase password recovery failed: %s", exc.message)
        if exc.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
            status_code = status.HTTP_429_TOO_MANY_REQUESTS
        elif exc.status_code in (
            status.HTTP_400_BAD_REQUEST,
            status.HTTP_401_UNAUTHORIZED,
            status.HTTP_403_FORBIDDEN,
        ):
            status_code = status.HTTP_401_UNAUTHORIZED
        elif exc.status_code < status.HTTP_500_INTERNAL_SERVER_ERROR:
            status_code = status.HTTP_400_BAD_REQUEST
        else:
            status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
        return send_auth_response(
            status_code,
            "Password recovery failed",
            data=None,
            error=exc.message,
        )
    except Exception:
        logger.exception("Unexpected error during password recovery")
        return send_auth_response(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "Internal server error",
            data=None,
            error="Password recovery failed",
        )


async def login(
    request: Request,
    database: AsyncSession,
) -> JSONResponse:
    """Authenticate a user and return a consistent JSON response."""
    try:
        request_payload, parse_error = await read_json_body(request)

        if parse_error is not None:
            return send_auth_response(
                status.HTTP_400_BAD_REQUEST,
                "Bad request",
                data=None,
                error=parse_error,
            )
        payload, validation_error = validate_request_model(
            request_payload,
            LoginRequest,
        )
        if payload is None:
            return send_auth_response(
                status.HTTP_400_BAD_REQUEST,
                "Bad request",
                data=None,
                error=validation_error,
            )
        data = await auth_service.login(
            database,
            email=str(payload.email),
            password=payload.password,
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
        logger.warning("Supabase login failed: %s", exc.message)
        if exc.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
            status_code = status.HTTP_429_TOO_MANY_REQUESTS
        elif exc.status_code < status.HTTP_500_INTERNAL_SERVER_ERROR:
            status_code = status.HTTP_401_UNAUTHORIZED
        else:
            status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
        return send_auth_response(
            status_code,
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


async def refresh_token(
    http_request: Request,
    database: AsyncSession,
) -> JSONResponse:
    """Refresh an authentication session and return a consistent JSON response."""
    try:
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
        claims = verify_jwt(refresh_token_value)
        if claims.get("token_type") != "refresh":
            raise ValueError("Invalid token type")
        data = await auth_service.refresh_token(
            database,
            claims=claims,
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
    except Exception:
        logger.exception("Unexpected error during token refresh")
        return send_auth_response(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "Internal server error",
            data=None,
            error="Token refresh failed",
        )
