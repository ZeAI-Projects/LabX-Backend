
import uuid
from typing import Annotated

import jwt
from fastapi import Header, HTTPException, status

from config import get_settings


def unauthorized() -> HTTPException:
    """Return a standardized unauthorized response."""
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required or token is invalid",
    )


async def get_authenticated_user_id(
    authorization: Annotated[str | None, Header()] = None,
) -> uuid.UUID:
    """Authenticate the request and return the user's UUID."""

    settings = get_settings()

    # Development-only mock authentication
    if (
        settings.app_env.strip().lower() == "development"
        and settings.mock_auth_enabled
        and settings.mock_user_id is not None
    ):
        return settings.mock_user_id

    # Authorization header validation
    if not authorization:
        raise unauthorized()

    scheme, separator, token = authorization.partition(" ")

    if (
        separator != " "
        or scheme.lower() != "bearer"
        or not token.strip()
    ):
        raise unauthorized()

    # JWT secret validation
    secret = (
        settings.supabase_secret_key
        or settings.supabase_service_role_key
    )

    if not secret:
        raise unauthorized()

    try:
        payload = jwt.decode(
            token.strip(),
            secret,
            algorithms=["HS256"],
            options={"require": ["sub"]},
        )

        authenticated_user_id = uuid.UUID(
            str(payload["sub"])
        )

        return authenticated_user_id

    except (jwt.PyJWTError, KeyError, TypeError, ValueError):
        raise unauthorized() from None
