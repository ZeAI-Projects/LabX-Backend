"""Resolve a verified Supabase identity or an explicitly configured development user."""

from dataclasses import dataclass
from uuid import UUID

import httpx
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from config import get_settings
from src.utils.api_errors import ApiError

bearer_auth = HTTPBearer(auto_error=False, scheme_name="BearerAuth")


@dataclass(frozen=True)
class AuthenticatedUser:
    """Identity obtained from auth or local configuration, never from a request body."""

    id: UUID
    email: str | None
    email_verified: bool = False


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_auth),
) -> AuthenticatedUser:
    """Use the configured local identity or verify the bearer token remotely."""
    settings = get_settings()
    if not settings.auth_enabled:
        return AuthenticatedUser(
            id=settings.dev_user_id,
            email=str(settings.dev_user_email),
            email_verified=True,
        )
    if credentials is None:
        raise ApiError(401, "Authentication is required.")
    if not settings.supabase_url or not settings.supabase_publishable_key:
        raise ApiError(503, "Authentication is not configured.")
    try:
        async with httpx.AsyncClient(timeout=settings.http_timeout_seconds) as client:
            response = await client.get(
                f"{str(settings.supabase_url).rstrip('/')}/auth/v1/user",
                headers={
                    "apikey": settings.supabase_publishable_key,
                    "Authorization": f"Bearer {credentials.credentials}",
                },
            )
    except httpx.RequestError as exc:
        raise ApiError(503, "Authentication service is unavailable.") from exc
    if response.status_code in (401, 403):
        raise ApiError(401, "The access token is invalid or expired.")
    if response.status_code != 200:
        raise ApiError(503, "Authentication service is unavailable.")
    try:
        identity = response.json()
        if identity.get("is_anonymous"):
            raise ApiError(403, "A registered account is required.")
        return AuthenticatedUser(
            id=UUID(identity["id"]),
            email=identity.get("email"),
            email_verified=bool(identity.get("email_confirmed_at")),
        )
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise ApiError(503, "Authentication service returned an invalid response.") from exc
