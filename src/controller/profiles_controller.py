
"""Thin Profile HTTP handlers."""

from uuid import UUID

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from src.service import profile_service
from src.service.auth_service import AuthenticatedUser
from src.utils.api_errors import envelope
from src.utils.profile_utils import parse_profile_update
from src.validators.validator import validate_query


async def get_profile(
    request: Request,
    database: AsyncSession,
    identity: AuthenticatedUser,
    profile_id: UUID | None = None,
) -> dict:
    """
    Return the authenticated founder's profile or another
    founder's redacted public profile.
    """

    validate_query(
        request.query_params,
        {"profile_id"},
    )

    result = await profile_service.get_profile(
        database,
        identity,
        profile_id,
    )

    return envelope(
        request,
        200,
        "Get own or another founder profile",
        result,
    )


async def put_profile(
    request: Request,
    database: AsyncSession,
    identity: AuthenticatedUser,
) -> dict:
    """
    Accept JSON or multipart profile updates.

    Founder Passport updates are handled by its separate module.
    """

    validate_query(
        request.query_params,
        set(),
    )

    profile, avatar = await parse_profile_update(
        request,
        identity.id,
    )

    result = await profile_service.update_profile(
        database,
        identity,
        profile,
        avatar,
    )

    return envelope(
        request,
        200,
        "Profile updated successfully",
        result,
    )
