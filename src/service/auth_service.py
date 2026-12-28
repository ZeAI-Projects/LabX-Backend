import logging
import uuid
from typing import Any

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from config import get_settings
from src.models.auth_model import User, UserRole
from src.repository import auth_repository
from src.utils.api_errors import ApiError
from src.utils.helper_utils import (
    SupabaseAuthError,
    generate_unique_username,
    session_tokens,
    supabase_request,
    verify_jwt,
)
from src.validators.auth_validations import validate_bearer_refresh_token

logger = logging.getLogger(__name__)


async def get_current_user(request: Request) -> uuid.UUID:
    """Verify the access token and return its user UUID."""
    settings = get_settings()
    if not settings.auth_enabled:
        if settings.dev_user_id is None:
            raise ApiError(401, "A configured development identity is required.")
        return settings.dev_user_id

    access_token = validate_bearer_refresh_token(
        request.headers.get("Authorization", "")
    )
    if access_token is None:
        raise ApiError(401, "A Bearer access token is required.")

    try:
        claims = verify_jwt(access_token)
        if claims.get("token_type") != "access":
            raise ValueError("Invalid token type")
        return uuid.UUID(str(claims["user_id"]))
    except (KeyError, TypeError, ValueError) as exc:
        raise ApiError(401, "A valid access token is required.") from exc


class EmailAlreadyRegisteredError(ValueError):
    """Represent an email address that already has a local account."""


async def register(
    database: AsyncSession,
    *,
    full_name: str,
    role: UserRole,
    email: str,
    password: str,
) -> dict[str, Any]:
    """Register a user and return the registration result."""
    try:
        existing_user = await auth_repository.get_user_by_email(database, email)
        if existing_user is not None:
            raise EmailAlreadyRegisteredError("Email already registered")
        signup_response = await supabase_request(
            "POST",
            "/auth/v1/signup",
            json={"email": email, "password": password},
        )
        supabase_user = signup_response.get("user")
        if not isinstance(supabase_user, dict):
            supabase_user = {}
        supabase_user_id = supabase_user.get("id") or signup_response.get("id")
        if not supabase_user_id:
            raise SupabaseAuthError(
                502,
                "Supabase registration did not return a user identifier",
            )
        user_id = uuid.UUID(str(supabase_user_id))
        username = await generate_unique_username(database, full_name)
        user = await auth_repository.create_user(
            database,
            user_id=user_id,
            name=full_name,
            username=username,
            email=email,
            role=role,
        )
        return session_tokens(user)
    except (EmailAlreadyRegisteredError, SupabaseAuthError):
        raise
    except Exception:
        logger.exception("Unexpected error in registration service")
        raise


async def send_otp(
    *,
    email: str,
) -> None:
    """Request a password recovery OTP from Supabase."""
    try:
        await supabase_request(
            "POST",
            "/auth/v1/recover",
            json={"email": email},
        )
    except SupabaseAuthError:
        raise
    except Exception:
        logger.exception("Unexpected error while requesting password recovery OTP")
        raise


async def forget_password(
    *,
    email: str,
    otp: str,
    new_password: str,
) -> None:
    """Verify a recovery OTP and update the user's Supabase password."""
    try:
        verification_response = await supabase_request(
            "POST",
            "/auth/v1/verify",
            json={
                "email": email,
                "token": otp,
                "type": "recovery",
            },
        )
        access_token = verification_response.get("access_token")
        if not isinstance(access_token, str) or not access_token:
            raise SupabaseAuthError(
                502,
                "Supabase recovery verification did not return an access token",
            )
        await supabase_request(
            "PUT",
            "/auth/v1/user",
            json={"password": new_password},
            authorization=f"Bearer {access_token}",
        )
    except SupabaseAuthError:
        raise
    except Exception:
        logger.exception("Password recovery failed")
        raise


async def verify_otp(
    database: AsyncSession,
    *,
    email: str,
    otp: str,
) -> None:
    """Verify an email or recovery OTP and update local verification state."""
    try:
        user = await auth_repository.get_user_by_email(database, email)
        if user is None:
            raise ValueError("User not found")
        if not user.is_active:
            raise ValueError("User account is inactive")

        verification_type = "recovery" if user.is_verified else "email"
        await supabase_request(
            "POST",
            "/auth/v1/verify",
            json={
                "email": email,
                "token": otp,
                "type": verification_type,
            },
        )

        user = await auth_repository.update_otp_verification(
            database,
            email=email,
            mark_verified=True,
        )
        if user is None:
            raise ValueError("User not found")
    except (SupabaseAuthError, ValueError):
        raise
    except Exception:
        logger.exception("OTP verification failed")
        raise


async def login(
    database: AsyncSession,
    *,
    email: str,
    password: str,
) -> dict[str, Any]:
    """Authenticate a local user with the client-supplied password hash."""
    try:
        await supabase_request(
            "POST",
            "/auth/v1/token?grant_type=password",
            json={"email": email, "password": password},
        )
        user = await auth_repository.get_user_by_email(database, email)
        print(f"User fetched from database: {user}")
        # for log purporse
        user_json = {
            "id": str(user.id),
            "name": user.name,
            "username": user.username,
            "email": user.email,
            "role": getattr(user.role, "value", user.role).lower(),
            "is_active": user.is_active,
            "is_verified": user.is_verified,
        }
        print(user_json)

        return session_tokens(user)
    except (SupabaseAuthError, ValueError):
        raise
    except Exception:
        logger.exception("Login failed")
        raise


async def refresh_token(
    database: AsyncSession,
    *,
    claims: dict[str, Any],
) -> dict[str, Any]:
    """Validate refresh-token claims and issue a new application token pair."""
    try:
        if claims.get("token_type") != "refresh":
            raise ValueError("Invalid token type")
        try:
            user_id = uuid.UUID(str(claims["user_id"]))
        except (KeyError, ValueError, TypeError) as exc:
            raise ValueError("Invalid refresh token") from exc

        user = await auth_repository.get_user_by_id(database, user_id)
        if user is None or not user.is_active:
            raise ValueError("Authenticated user not found")
        return session_tokens(user)
    except ValueError:
        raise
    except Exception:
        logger.exception("Token refresh failed")
        raise
