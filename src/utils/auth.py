import uuid

import httpx
from fastapi import Header, HTTPException, status
from sqlalchemy import select

from config import get_settings
from database import session_factory


async def get_authenticated_labx_user(
    authorization: str | None = Header(default=None),
) -> uuid.UUID:
    """Validate a Supabase access token and resolve the LabX users.id UUID."""
    settings = get_settings()
    environment = settings.app_env.strip().lower()
    if (
        settings.mock_auth_enabled
        and environment in {"development", "dev", "mock", "test"}
    ):
        if not settings.mock_user_id:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="MOCK_USER_ID is not configured",
            )
        try:
            return uuid.UUID(settings.mock_user_id)
        except (TypeError, ValueError, AttributeError):
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="MOCK_USER_ID must be a valid UUID",
            )

    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication is missing or invalid",
        )

    scheme, separator, access_token = authorization.partition(" ")
    if separator != " " or scheme.lower() != "bearer" or not access_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication is missing or invalid",
        )

    if not settings.supabase_publishable_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Supabase authentication is not configured",
        )
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                f"{str(settings.supabase_url).rstrip('/')}/auth/v1/user",
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "apikey": settings.supabase_publishable_key,
                },
            )
    except httpx.RequestError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication is missing or invalid",
        )

    if response.status_code != status.HTTP_200_OK:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication is missing or invalid",
        )

    payload = response.json()
    supabase_user_id = payload.get("id")
    try:
        verified_supabase_uuid = uuid.UUID(str(supabase_user_id))
    except (TypeError, ValueError, AttributeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication is missing or invalid",
        )

    from src.models.user_model import User

    try:
        async with session_factory()() as database:
            result = await database.execute(
                select(User.id).where(User.id == verified_supabase_uuid)
            )
            labx_user_id = result.scalar_one_or_none()
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unable to resolve authenticated LabX user",
        )
    if labx_user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated user has no verified LabX user mapping",
        )
    return labx_user_id
