
"""Bounded HTTP transport parsing and request tracing shared by controllers."""

import json
import logging

from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import Request, Response
from starlette.datastructures import FormData, UploadFile

from src.utils.api_errors import ApiError, unexpected_error_response
from src.validators.validator import MIB, Payload, validate_payload


logger = logging.getLogger(__name__)


@asynccontextmanager
async def bounded_form(
    request: Request,
    allowed: set[str],
) -> AsyncIterator[FormData]:
    """Bound the entire multipart body before parsing and always close uploaded files."""

    if (
        request.headers.get("content-type", "")
        .split(";")[0]
        .strip()
        .lower()
        != "multipart/form-data"
    ):
        raise ApiError(
            400,
            "Use multipart/form-data with JSON profile/passport parts.",
        )

    body = await bounded_body(request, 4 * MIB)

    async def receive() -> dict:
        """Replay the bounded body to Starlette's multipart parser."""
        return {
            "type": "http.request",
            "body": bytes(body),
            "more_body": False,
        }

    bounded_request = Request(request.scope, receive)

    async with bounded_request.form(
        max_files=8,
        max_fields=5,
        max_part_size=64 * 1024,
    ) as form:

        keys = [
            key
            for key, _ in form.multi_items()
        ]

        if set(keys) - allowed:
            raise ApiError(
                400,
                "Unsupported multipart fields.",
            )

        if any(
            keys.count(key) > 1
            for key in set(keys) - {"evidence_files"}
        ):
            raise ApiError(
                400,
                "JSON and image parts must not be repeated.",
            )

        yield form


async def json_part(
    form: FormData,
    name: str,
    schema: type[Payload],
    required: bool = False,
    *,
    validate_fields: Callable[[dict], None] | None = None,
) -> Payload | None:
    """Accept text JSON or an application/json Blob without trusting extra fields."""

    value = form.get(name)

    if value is None:
        if required:
            raise ApiError(
                422,
                f"{name} is required.",
            )

        return None

    if isinstance(value, UploadFile):
        if value.content_type != "application/json":
            raise ApiError(
                400,
                f"{name} must contain JSON.",
            )

        value = await value.read(64 * 1024 + 1)

    if len(value) > 64 * 1024:
        raise ApiError(
            422,
            f"{name} may be at most 64 KiB.",
        )

    try:
        decoded = json.loads(value)

    except (ValueError, UnicodeDecodeError) as exc:
        raise ApiError(
            400,
            f"{name} contains malformed JSON.",
        ) from exc

    if not isinstance(decoded, dict):
        raise ApiError(
            422,
            f"{name} must be a JSON object.",
        )

    if validate_fields:
        validate_fields(decoded)

    return validate_payload(
        decoded,
        schema,
        name,
    )


async def bounded_body(
    request: Request,
    limit: int,
) -> bytes:
    """Enforce the size limit on streamed bytes, regardless of Content-Length."""

    body = bytearray()

    async for chunk in request.stream():

        if len(body) + len(chunk) > limit:
            raise ApiError(
                413,
                f"The request body may be at most {limit} bytes.",
            )

        body.extend(chunk)

    return bytes(body)


async def json_body(
    request: Request,
    schema: type[Payload],
    *,
    validate_fields: Callable[[dict], None] | None = None,
) -> Payload:
    """Bound JSON before decoding the embedded avatar."""

    body = await bounded_body(
        request,
        MIB,
    )

    try:
        decoded = json.loads(body)

    except (ValueError, UnicodeDecodeError) as exc:
        raise ApiError(
            400,
            "The request contains malformed JSON.",
        ) from exc

    if not isinstance(decoded, dict):
        raise ApiError(
            422,
            "The request must be a JSON object.",
        )

    if validate_fields:
        validate_fields(decoded)

    return validate_payload(
        decoded,
        schema,
        "body",
    )


async def request_context(
    request: Request,
    call_next: Callable[
        [Request],
        Awaitable[Response],
    ],
) -> Response:
    """Attach trace IDs and log unexpected exceptions with full traceback."""

    request.state.request_id = uuid4()

    try:
        response = await call_next(request)

    except Exception as exc:

        logger.exception(
            "Unhandled exception | request_id=%s | method=%s | path=%s | exception=%s",
            request.state.request_id,
            request.method,
            request.url.path,
            type(exc).__name__,
        )

        response = unexpected_error_response(
            request,
            exc,
        )

    response.headers["X-Request-ID"] = str(
        request.state.request_id
    )

    if request.url.path.startswith("/api/v1/"):
        response.headers["Cache-Control"] = "no-store"

    return response
