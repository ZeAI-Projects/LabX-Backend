"""HTTP parsing and responses for the consolidated profile contract."""

import json
from contextlib import asynccontextmanager
from uuid import UUID

from fastapi import Depends, Request
from pydantic import BaseModel, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.datastructures import FormData, UploadFile

from database import get_db_session
from src.models.profile_schemas import (
    FounderPassportApplicationDetails,
    FounderPassportDraftPayload,
    PassportSubmissionDetails,
    ProfileUpdateFields,
)
from src.service.auth_service import AuthenticatedUser, get_current_user
from src.service.profile_service import ProfileService
from src.service.storage_service import MIB, prepare_upload
from src.utils.api_errors import ApiError, envelope


def validate_query(request: Request, allowed: set[str]) -> None:
    """Reject unsupported and repeated query parameters as specified by Swagger."""
    keys = [key for key, _ in request.query_params.multi_items()]
    if set(keys) - allowed or len(keys) != len(set(keys)):
        raise ApiError(400, "Unsupported or repeated query parameters.")


@asynccontextmanager
async def bounded_form(request: Request, allowed: set[str]):
    """Bound the entire multipart body before parsing and always close uploaded files."""
    if request.headers.get("content-type", "").split(";")[0].strip().lower() != "multipart/form-data":
        raise ApiError(400, "Use multipart/form-data with JSON profile/passport parts.")
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 13 * MIB:
            raise ApiError(413, "The total request may be at most 13 MiB.")
        body.extend(chunk)

    async def receive():
        """Replay the bounded body to Starlette's multipart parser."""
        return {"type": "http.request", "body": bytes(body), "more_body": False}

    bounded_request = Request(request.scope, receive)
    async with bounded_request.form(max_files=8, max_fields=5, max_part_size=64 * 1024) as form:
        keys = [key for key, _ in form.multi_items()]
        if set(keys) - allowed:
            raise ApiError(400, "Unsupported multipart fields.")
        if any(keys.count(key) > 1 for key in set(keys) - {"evidence_files"}):
            raise ApiError(400, "JSON and image parts must not be repeated.")
        yield form


async def json_part(form: FormData, name: str, schema: type[BaseModel], required: bool = False):
    """Accept text JSON or an application/json Blob without trusting extra fields."""
    value = form.get(name)
    if value is None:
        if required:
            raise ApiError(422, f"{name} is required.")
        return None
    if isinstance(value, UploadFile):
        if value.content_type != "application/json":
            raise ApiError(400, f"{name} must contain JSON.")
        value = await value.read(64 * 1024 + 1)
    if len(value) > 64 * 1024:
        raise ApiError(422, f"{name} may be at most 64 KiB.")
    try:
        decoded = json.loads(value)
    except (ValueError, UnicodeDecodeError) as exc:
        raise ApiError(400, f"{name} contains malformed JSON.") from exc
    if not isinstance(decoded, dict):
        raise ApiError(422, f"{name} must be a JSON object.")
    if schema is ProfileUpdateFields:
        unsupported = sorted(set(decoded) - set(schema.model_fields))
        if unsupported:
            raise ApiError(
                422,
                "Unsupported editable fields for the users ER: "
                + ", ".join(unsupported)
                + ". Editable profile fields are display_name, user_name and email; use avatar_image for uploads.",
            )
    try:
        return schema.model_validate(decoded)
    except ValidationError as exc:
        fields = [".".join(str(part) for part in item["loc"]) or name for item in exc.errors()]
        raise ApiError(422, f"Invalid {name} fields: " + ", ".join(fields)) from exc


async def image_part(form: FormData, name: str, owner: UUID):
    """Validate an optional profile image upload."""
    value = form.get(name)
    if value is None:
        return None
    if not isinstance(value, UploadFile):
        raise ApiError(422, f"{name} must be a file.")
    return await prepare_upload(value, owner, evidence=False)


async def evidence_parts(form: FormData, owner: UUID) -> list:
    """Apply evidence limits before uploading any object."""
    files = form.getlist("evidence_files")
    if len(files) > 3:
        raise ApiError(422, "At most three evidence files are permitted.")
    uploads = []
    for file in files:
        if not isinstance(file, UploadFile):
            raise ApiError(422, "evidence_files must contain files.")
        uploads.append(await prepare_upload(file, owner, evidence=True))
    if sum(len(file.content) for file in uploads) > 2 * MIB:
        raise ApiError(422, "Combined evidence files may be at most 2 MiB.")
    return uploads


async def get_profile(
    request: Request,
    profile_id: UUID | None = None,
    identity: AuthenticatedUser = Depends(get_current_user),
    database: AsyncSession = Depends(get_db_session),
):
    """Retrieve the caller's profile or a redacted external profile."""
    validate_query(request, {"profile_id"})
    result = await ProfileService(database).read(identity, profile_id)
    return envelope(request, 200, "Profile and Founder Passport retrieved successfully", result)


async def put_profile(
    request: Request,
    identity: AuthenticatedUser = Depends(get_current_user),
    database: AsyncSession = Depends(get_db_session),
):
    """Parse partial profile and draft JSON parts plus optional uploads."""
    validate_query(request, set())
    allowed = {"profile", "founder_passport", "avatar_image", "banner_image", "evidence_files"}
    async with bounded_form(request, allowed) as form:
        if "banner_image" in form:
            raise ApiError(422, "banner_image is unsupported: the users ER has no banner field.")
        profile = await json_part(form, "profile", ProfileUpdateFields)
        draft = await json_part(form, "founder_passport", FounderPassportDraftPayload)
        if profile is None and draft is None:
            raise ApiError(422, "Supply profile and/or founder_passport.")
        if profile is None and "avatar_image" in form:
            raise ApiError(422, "Image files require a profile JSON part.")
        if draft is None and "evidence_files" in form:
            raise ApiError(422, "Evidence files require a founder_passport JSON part.")
        avatar = await image_part(form, "avatar_image", identity.id)
        evidence = await evidence_parts(form, identity.id)
        result = await ProfileService(database).update(
            identity, profile, draft, avatar=avatar, evidence=evidence
        )
    return envelope(request, 200, "Profile and Founder Passport updated successfully", result)


async def post_founder_passport(
    request: Request,
    identity: AuthenticatedUser = Depends(get_current_user),
    database: AsyncSession = Depends(get_db_session),
):
    """Submit a first-time application only after explicit applicant confirmation."""
    validate_query(request, set())
    async with bounded_form(request, {"passport_details", "submission_details", "evidence_files"}) as form:
        details = await json_part(form, "passport_details", FounderPassportApplicationDetails, required=True)
        await json_part(form, "submission_details", PassportSubmissionDetails, required=True)
        evidence = await evidence_parts(form, identity.id)
        result = await ProfileService(database).submit(identity, details, evidence)
    return envelope(request, 202, "Founder Passport application submitted for review", result)
