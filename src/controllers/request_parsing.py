"""Bounded HTTP body parsing shared by Profile and Passport controllers."""

import base64
import binascii
import io
import json
from contextlib import asynccontextmanager
from uuid import UUID

from fastapi import Request
from pydantic import BaseModel, ValidationError
from starlette.datastructures import FormData, Headers, UploadFile

from src.models.profile_schemas import ProfileUpdateFields, ProfileUpdateRequest
from src.service.storage_service import MIB, prepare_upload
from src.utils.api_errors import ApiError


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
    body = await bounded_body(request, 4 * MIB)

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
    return validate_payload(decoded, schema, name)


def validate_payload(decoded: dict, schema: type[BaseModel], name: str):
    """Reject unsupported profile fields consistently across both transports."""
    profile = decoded.get("profile") if schema is ProfileUpdateRequest else decoded
    if schema in {ProfileUpdateFields, ProfileUpdateRequest} and isinstance(profile, dict):
        unsupported = sorted(set(profile) - set(ProfileUpdateFields.model_fields))
        if unsupported:
            raise ApiError(
                422,
                "Read-only or unsupported editable fields for ER 1.13: "
                + ", ".join(unsupported)
                + ". Only display_name and avatar are editable; username and email are read-only.",
            )
    try:
        return schema.model_validate(decoded)
    except ValidationError as exc:
        fields = [".".join(str(part) for part in item["loc"]) or name for item in exc.errors()]
        raise ApiError(422, f"Invalid {name} fields: " + ", ".join(fields)) from exc


async def bounded_body(request: Request, limit: int) -> bytes:
    """Enforce the size limit on streamed bytes, regardless of Content-Length."""
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > limit:
            raise ApiError(413, f"The request body may be at most {limit} bytes.")
        body.extend(chunk)
    return bytes(body)


async def json_body(request: Request, schema: type[BaseModel]):
    """Bound JSON before decoding the embedded avatar."""
    body = await bounded_body(request, MIB)
    try:
        decoded = json.loads(body)
    except (ValueError, UnicodeDecodeError) as exc:
        raise ApiError(400, "The request contains malformed JSON.") from exc
    if not isinstance(decoded, dict):
        raise ApiError(422, "The request must be a JSON object.")
    return validate_payload(decoded, schema, "body")


async def json_avatar(avatar, owner: UUID):
    """Verify MIME, declared size, base64 bytes and signature using the upload validator."""
    if avatar is None:
        return None
    prefix, encoded = avatar.dataUrl.split(",", 1)
    if prefix != f"data:{avatar.type};base64":
        raise ApiError(422, "Avatar data URL does not match its declared MIME type.")
    try:
        content = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise ApiError(422, "Avatar data URL contains invalid base64.") from exc
    if len(content) != avatar.size:
        raise ApiError(422, "Avatar decoded size does not match its declared size.")
    file = UploadFile(
        io.BytesIO(content), filename=avatar.name, headers=Headers({"content-type": avatar.type})
    )
    try:
        return await prepare_upload(file, owner, evidence=False)
    finally:
        await file.close()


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
