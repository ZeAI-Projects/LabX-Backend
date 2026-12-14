import logging
import re
import uuid
from typing import Any

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from config import get_settings
from src.models.auth_model import User, UserRole
from src.repository import auth_repository
from src.validators.auth_validations import FOUNDER_ROLE_ID

logger = logging.getLogger(__name__)


class SupabaseAuthError(Exception):
    def __init__(self, status_code: int, message: str):
        try:
            super().__init__(message)
            self.status_code = status_code
            self.message = message
        except Exception:
            logger.exception("Failed to initialize Supabase authentication error")
            raise


def _supabase_headers() -> dict[str, str]:
    try:
        settings = get_settings()
        return {
            "apikey": settings.supabase_publishable_key,
            "Authorization": f"Bearer {settings.supabase_publishable_key}",
            "Content-Type": "application/json",
        }
    except Exception:
        logger.exception("Failed to prepare Supabase request headers")
        raise


def _base_url() -> str:
    try:
        base_url = str(get_settings().supabase_url).rstrip("/")
        rest_api_suffix = "/rest/v1"
        if base_url.endswith(rest_api_suffix):
            return base_url[: -len(rest_api_suffix)]
        return base_url
    except Exception:
        logger.exception("Failed to resolve Supabase base URL")
        raise


def _derive_username(full_name: str) -> str:
    try:
        normalized = re.sub(r"[^a-z0-9]+", ".", full_name.lower()).strip(".")
        return normalized[:80] or "labx.user"
    except Exception:
        logger.exception("Failed to derive username")
        raise


async def _generate_unique_username(
    database: AsyncSession,
    full_name: str,
) -> str:
    try:
        base_username = _derive_username(full_name)
        candidate = base_username
        if not await auth_repository.username_exists(database, candidate):
            return candidate

        for _ in range(10):
            suffix = uuid.uuid4().hex[:6]
            candidate = f"{base_username[:93]}.{suffix}"
            if not await auth_repository.username_exists(database, candidate):
                return candidate
        raise RuntimeError("Unable to generate a unique username")
    except Exception:
        logger.exception("Failed to generate a unique username")
        raise


async def _supabase_request(
    method: str,
    path: str,
    *,
    json: dict[str, Any] | None = None,
    authorization: str | None = None,
) -> dict[str, Any]:
    try:
        headers = _supabase_headers()
        if authorization:
            headers["Authorization"] = authorization

        async with httpx.AsyncClient(timeout=15.0) as client:
            try:
                response = await client.request(
                    method,
                    f"{_base_url()}{path}",
                    headers=headers,
                    json=json,
                )
            except httpx.RequestError as exc:
                raise SupabaseAuthError(503, "Authentication service unavailable") from exc

        if response.status_code >= 400:
            payload = response.json() if response.content else {}
            message = payload.get("msg") or payload.get("error_description") or payload.get("message")
            raise SupabaseAuthError(response.status_code, message or "Authentication request failed")
        if not response.content:
            return {}
        return response.json()
    except Exception:
        logger.exception("Supabase authentication request failed")
        raise


def _auth_payload(payload: dict[str, Any]) -> dict[str, Any]:
    try:
        session = payload.get("session")
        session_data = session if isinstance(session, dict) else {}
        user = payload.get("user") or session_data.get("user") or payload
        return {
            "access_token": (
                payload.get("access_token")
                or session_data.get("access_token")
                or ""
            ),
            "refresh_token": (
                payload.get("refresh_token")
                or session_data.get("refresh_token")
                or ""
            ),
            "user": user,
        }
    except Exception:
        logger.exception("Failed to parse Supabase authentication response")
        raise


def _role_name(role: UserRole) -> str:
    try:
        return role.value
    except Exception:
        logger.exception("Failed to resolve user role name")
        raise


def _profile(user: User) -> dict[str, str]:
    try:
        return {
            "email": user.email,
            "user_name": user.username,
            "full_name": user.name,
            "role": _role_name(user.role),
        }
    except Exception:
        logger.exception("Failed to build user profile")
        raise


async def register(
    database: AsyncSession,
    *,
    full_name: str,
    role_id: uuid.UUID,
    email: str,
    password: str,
) -> tuple[dict[str, Any], User | None, bool]:
    try:
        if role_id != FOUNDER_ROLE_ID:
            raise ValueError("Unsupported role")

        existing_user = await auth_repository.get_user_by_email(database, email)
        if existing_user is not None:
            raise ValueError("Email already registered")

        payload = await _supabase_request(
            "POST",
            "/auth/v1/signup",
            json={"email": email, "password": password},
        )
        auth_payload = _auth_payload(payload)
        supabase_user = auth_payload["user"]
        supabase_user_id = supabase_user.get("id") or payload.get("id")
        if not supabase_user_id:
            raise SupabaseAuthError(
                502,
                "Supabase registration did not return a user identifier",
            )
        print("Supabase registration did not return a user identifier")
        user_id = uuid.UUID(str(supabase_user_id))
        username = await _generate_unique_username(database, full_name)
        user = await auth_repository.create_user(
            database,
            user_id=user_id,
            name=full_name,
            username=username,
            email=email,
            role=UserRole.FOUNDER,
        )

        requires_email_confirmation = not (
            auth_payload["access_token"] and auth_payload["refresh_token"]
        )
        if requires_email_confirmation:
            return {}, user, True

        return {
            "access_token": auth_payload["access_token"],
            "refresh_token": auth_payload["refresh_token"],
            "user_details": _profile(user),
        }, user, False
    except Exception:
        logger.exception("Registration failed")
        raise


async def verify_otp(
    database: AsyncSession,
    *,
    email: str,
    otp: str,
) -> User:
    try:
        await _supabase_request(
            "POST",
            "/auth/v1/verify",
            json={"email": email, "token": otp, "type": "email"},
        )
        user = await auth_repository.update_otp_verification(
            database,
            email=email,
            otp=otp,
        )
        if user is None:
            raise ValueError("User not found")
        return user
    except Exception:
        logger.exception("OTP verification failed")
        raise


async def login(
    database: AsyncSession,
    *,
    email: str,
    password: str,
) -> dict[str, Any]:
    try:
        payload = await _supabase_request(
            "POST",
            "/auth/v1/token?grant_type=password",
            json={"email": email, "password": password},
        )
        auth_payload = _auth_payload(payload)
        user = await auth_repository.get_user_by_email(database, email)
        if user is None:
            raise ValueError(
                "Local user account is not registered; complete registration first"
            )
        return {
            "access_token": auth_payload["access_token"],
            "refresh_token": auth_payload["refresh_token"],
            "user_details": _profile(user),
        }
    except Exception:
        logger.exception("Login failed")
        raise


async def refresh_token(
    database: AsyncSession,
    *,
    refresh_token_value: str,
) -> dict[str, Any]:
    try:
        payload = await _supabase_request(
            "POST",
            "/auth/v1/token?grant_type=refresh_token",
            json={"refresh_token": refresh_token_value},
        )
        auth_payload = _auth_payload(payload)
        supabase_user = auth_payload["user"]
        supabase_user_id = supabase_user.get("id")
        user = None
        if supabase_user_id:
            user = await auth_repository.get_user_by_id(
                database,
                uuid.UUID(str(supabase_user_id)),
            )
        if user is None:
            email = supabase_user.get("email")
            if email:
                user = await auth_repository.get_user_by_email(database, email)
        if user is None:
            raise ValueError("Authenticated user not found")
        return {
            "access_token": auth_payload["access_token"],
            "refresh_token": auth_payload["refresh_token"],
            "user_details": _profile(user),
        }
    except Exception:
        logger.exception("Token refresh failed")
        raise
