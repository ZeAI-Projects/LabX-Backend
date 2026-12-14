"""Thin Profile HTTP handlers."""

from uuid import UUID

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db_session
from src.controllers.request_parsing import (
    bounded_form,
    image_part,
    json_avatar,
    json_body,
    json_part,
    validate_query,
)
from src.models.profile_schemas import ProfileUpdateFields, ProfileUpdateRequest
from src.service.auth_service import AuthenticatedUser, get_current_user
from src.service.profile_service import ProfileService
from src.utils.api_errors import ApiError, envelope


async def get_profile(
    request: Request,
    profile_id: UUID | None = None,
    identity: AuthenticatedUser = Depends(get_current_user),
    database: AsyncSession = Depends(get_db_session),
):
    """Return the owner profile or a redacted public profile."""
    validate_query(request, {"profile_id"})
    result = await ProfileService(database).read(identity, profile_id)
    return envelope(request, 200, "Get own or another founder profile", result)


async def put_profile(
    request: Request,
    identity: AuthenticatedUser = Depends(get_current_user),
    database: AsyncSession = Depends(get_db_session),
):
    """Accept JSON or multipart profile edits; Passport writes have a separate route."""
    validate_query(request, set())
    content_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if content_type == "application/json":
        payload = await json_body(request, ProfileUpdateRequest)
        profile = payload.profile
        avatar = await json_avatar(profile.avatar, identity.id)
    else:
        async with bounded_form(request, {"profile", "avatar_image", "banner_image"}) as form:
            if "banner_image" in form:
                raise ApiError(422, "banner_image is unsupported: ER 1.13 has no banner field.")
            profile = await json_part(form, "profile", ProfileUpdateFields, required=True)
            if "avatar" in profile.model_fields_set:
                raise ApiError(
                    422, "Use avatar_image for multipart uploads; use JSON avatar: null for removal."
                )
            avatar = await image_part(form, "avatar_image", identity.id)
    result = await ProfileService(database).update(identity, profile, avatar)
    return envelope(request, 200, "Profile updated successfully", result)
