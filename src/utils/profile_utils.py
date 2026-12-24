"""Profile request parsing and response mapping shared by the HTTP and service layers."""

from uuid import UUID

from fastapi import Request

from src.models.profile_model import User
from src.models.profile_schemas import ProfileReadData, ProfileUpdateFields, ProfileUpdateRequest
from src.models.upload_model import PreparedUpload
from src.utils.dates import as_utc
from src.utils.request_utils import bounded_form, json_body, json_part
from src.validators.validator import (
    image_part,
    json_avatar,
    validate_multipart_avatar,
    validate_profile_body,
    validate_profile_fields,
    validate_profile_multipart,
)


async def parse_profile_update(
    request: Request, owner: UUID
) -> tuple[ProfileUpdateFields, PreparedUpload | None]:
    """Parse the two supported transports into the same validated edit and optional file."""
    content_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if content_type == "application/json":
        payload = await json_body(request, ProfileUpdateRequest, validate_fields=validate_profile_body)
        return payload.profile, await json_avatar(payload.profile.avatar, owner)
    async with bounded_form(request, {"profile", "avatar_image", "banner_image"}) as form:
        validate_profile_multipart(form)
        profile = await json_part(
            form, "profile", ProfileUpdateFields, required=True, validate_fields=validate_profile_fields
        )
        validate_multipart_avatar(profile)
        return profile, await image_part(form, "avatar_image", owner)


def profile_view(
    user: User,
    current: bool,
    projects: list[dict],
    achievements: list,
    completed_missions: int,
    progress: dict,
) -> ProfileReadData:
    """Unsupported ER fields retain null/empty defaults; public views redact private data."""
    details = {
        "user_uuid": user.id,
        "display_name": user.name,
        "role": user.role.title(),
        "user_name": user.username,
        "avatar_url": user.avatar_url,
        "has_founder_passport": user.has_founder_passport,
        "email": user.email if current else None,
    }
    overview = {}
    if current:
        earned = [
            {
                "achievement_id": achievement.id,
                "achievement_name": achievement.achievement_name,
                "description": achievement.description or "",
                "icon_url": achievement.badge_icon_url,
                "earned_at": as_utc(awarded_at),
            }
            for achievement, awarded_at in achievements
        ]
        # Progress is keyed by UUID in the repository.
        by_id = {str(key): value for key, value in progress.items()}
        overview = {
            "kpi": {
                "projects_count": len(projects),
                "completed_missions": completed_missions,
                "earned_badges": len(earned),
                "labx_points": user.labx_points,
            },
            "project_progression": [
                {
                    "project_uuid": project["project_uuid"],
                    "name": project["project_name"],
                    "domain": project["domain"] or "",
                    **by_id[project["project_uuid"]],
                }
                for project in projects[:2]
            ],
            "achievements": {"total_achievements": len(earned), "earned_achievements": earned},
        }
    return ProfileReadData(
        profileType="SELF" if current else "OTHER", profile_details=details, overview=overview
    )
