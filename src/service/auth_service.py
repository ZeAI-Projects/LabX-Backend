import logging
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from src.models.auth_model import User, UserRole
from src.repository import auth_repository
from src.utils.helper_utils import (
    SupabaseAuthError,
    decode_jwt,
    generate_unique_username,
    session_tokens,
    supabase_request,
)

logger = logging.getLogger(__name__)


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
    database: AsyncSession,
    *,
    email: str,
) -> None:
    """Resend the Supabase signup OTP for an unverified local user."""
    try:
        user = await auth_repository.get_user_by_email(database, email)
        if user is None:
            raise ValueError("User not found")
        if not user.is_active:
            raise ValueError("User account is inactive")
        if user.is_verified:
            raise ValueError("Email address is already verified")
        await supabase_request(
            "POST",
            "/auth/v1/resend",
            json={"type": "signup", "email": email},
        )
    except (SupabaseAuthError, ValueError):
        raise
    except Exception:
        logger.exception("Unexpected error while sending signup OTP")
        raise


async def forget_password(*, email: str) -> None:
    """Request a password recovery email from Supabase Auth."""
    try:
        await supabase_request(
            "POST",
            "/auth/v1/recover",
            json={"email": email},
        )
    except SupabaseAuthError:
        raise
    except Exception:
        logger.exception("Password recovery request failed")
        raise


async def verify_otp(
    database: AsyncSession,
    *,
    email: str,
    otp: str,
) -> User:
    """Verify an email OTP with Supabase and update the local user record."""
    try:
        await supabase_request(
            "POST",
            "/auth/v1/verify",
            json={"email": email, "token": otp, "type": "signup"},
        )
        user = await auth_repository.update_otp_verification(
            database,
            email=email,
            otp=otp,
        )
        if user is None:
            raise ValueError("User not found")
        return user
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
        
        # for log purporse
        user_json = {
            "id": str(user.id),
            "name": user.name,
            "username": user.username,
            "email": user.email,
            "role": user.role.value,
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
    refresh_token_value: str,
) -> dict[str, Any]:
    """Validate an app refresh token and issue a new token pair."""
    try:
        claims = decode_jwt(
            refresh_token_value,
            expected_token_type="refresh",
        )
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
