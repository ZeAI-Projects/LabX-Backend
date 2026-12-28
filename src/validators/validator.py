
"""Shared request and feature validation for the application APIs."""

import base64
import binascii
import io
from collections.abc import Collection, Iterable
from typing import Literal, TypeVar
from uuid import UUID, uuid4

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
)
from starlette.datastructures import (
    FormData,
    Headers,
    QueryParams,
    UploadFile,
)

from src.models.passport_schemas import PassportSubmissionDetails
from src.models.profile_schemas import ProfileImage, ProfileUpdateFields
from src.models.upload_model import PreparedUpload
from src.utils.api_errors import (
    ApiError,
    InvalidFilterQuery,
    QueryValidationError,
)


Payload = TypeVar("Payload", bound=BaseModel)


# =========================================================
# COMMON VALIDATORS
# =========================================================

def unique_domains(
    value: list[UUID] | None,
) -> list[UUID] | None:
    """Reject duplicate UUIDs even when text representations differ."""

    if value and len(set(value)) != len(value):
        raise ValueError("Each domain must be unique.")

    return value


def validate_query(
    params: QueryParams,
    allowed: set[str],
) -> None:
    """Reject unsupported or repeated Profile and Passport query parameters."""

    keys = [
        key
        for key, _ in params.multi_items()
    ]

    if set(keys) - allowed or len(keys) != len(set(keys)):
        raise ApiError(
            400,
            "Unsupported or repeated query parameters.",
        )


def validate_scalar_parameters(
    params: QueryParams,
    fields: Iterable[str],
    *,
    first_only: bool = False,
) -> None:
    """Permit repeated domain selections while rejecting repeated scalar fields."""

    details = [
        {
            "field": field,
            "reason": "Supply this parameter only once.",
        }
        for field in fields
        if field != "domain"
        and len(params.getlist(field)) > 1
    ]

    if details:
        raise QueryValidationError(
            details[:1] if first_only else details
        )


def validate_payload(
    decoded: dict,
    schema: type[Payload],
    name: str,
) -> Payload:
    """Apply a request schema without echoing submitted values in errors."""

    try:
        return schema.model_validate(decoded)

    except ValidationError as exc:
        fields = [
            ".".join(str(part) for part in item["loc"]) or name
            for item in exc.errors()
        ]

        raise ApiError(
            422,
            f"Invalid {name} fields: " + ", ".join(fields),
        ) from exc


# =========================================================
# EMPLOYEE VALIDATORS
# =========================================================

class EmployeeListParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    search: str | None = Field(
        default=None,
        max_length=200,
    )

    page: int = Field(
        default=1,
        ge=1,
    )

    limit: int = Field(
        default=10,
        ge=1,
        le=100,
    )

    sort_by: Literal["asc", "desc"] = "asc"

    sort_column: Literal[
        "first_name",
        "last_name",
        "email",
        "salary",
        "joining_date",
        "is_active",
    ] = "first_name"

    @field_validator(
        "sort_by",
        "sort_column",
        mode="before",
    )
    @classmethod
    def normalize_sort(cls, value):
        """Preserve case-insensitive sort parameter behavior."""

        return (
            value.lower()
            if isinstance(value, str)
            else value
        )


def clean_search(
    value: str | None,
) -> str | None:
    """Treat surrounding whitespace as empty and reject null characters."""

    if value and "\x00" in value:
        raise ValueError(
            "Search cannot contain a null character."
        )

    return (value or "").strip() or None


def validate_level(
    value: object,
) -> object:
    """Accept integer query text without coercing decimals or booleans."""

    if value is None or type(value) is int:
        return value

    if (
        isinstance(value, str)
        and value.isascii()
        and value.isdecimal()
    ):
        return value

    raise ValueError(
        "Level must be a positive integer."
    )


# =========================================================
# FILTER VALIDATORS
# =========================================================

def validate_filter_user(
    selected_user: UUID | None,
    user_id: UUID,
) -> None:
    """A client-supplied selector must never switch the authenticated account."""

    if (
        selected_user is not None
        and selected_user != user_id
    ):
        raise InvalidFilterQuery(
            "user_uuid",
            "Must match the authenticated founder.",
        )


def validate_filter_domains(
    selected: list[UUID] | None,
    available: Collection[UUID],
) -> None:
    """Reject domain IDs missing from the active domain catalog."""

    if selected and not set(selected).issubset(available):
        raise InvalidFilterQuery(
            "domain",
            "Select only existing active domain IDs.",
        )


# =========================================================
# FILE UPLOAD VALIDATORS
# =========================================================

MIB = 1024 * 1024


FILE_SIGNATURES = {
    "image/jpeg": (
        b"\xff\xd8\xff",
        ".jpg",
    ),
    "image/png": (
        b"\x89PNG\r\n\x1a\n",
        ".png",
    ),
    "application/pdf": (
        b"%PDF-",
        ".pdf",
    ),
}


async def prepare_upload(
    file: UploadFile,
    owner: UUID,
    evidence: bool,
) -> PreparedUpload:
    """
    Limit bytes and inspect the file signature independently
    of its filename.
    """

    allowed = (
        FILE_SIGNATURES
        if evidence
        else {
            key: value
            for key, value in FILE_SIGNATURES.items()
            if key.startswith("image/")
        }
    )

    if file.content_type not in allowed:
        raise ApiError(
            422,
            "Unsupported file type. Use JPEG/PNG images or PDF evidence.",
        )

    limit = (
        MIB
        if evidence
        else MIB // 2
    )

    content = await file.read(
        limit + 1,
    )

    if len(content) > limit:
        raise ApiError(
            422,
            "Evidence files may be at most 1 MiB; "
            "profile images at most 512 KiB.",
        )

    signature, extension = allowed[file.content_type]

    if not content.startswith(signature):
        raise ApiError(
            422,
            "The file contents do not match its declared type.",
        )

    name = (
        (file.filename or "evidence")
        .replace("\\", "/")
        .rsplit("/", 1)[-1]
    )

    name = "".join(
        character
        for character in name
        if character.isprintable()
    )[:180] or "evidence"

    return PreparedUpload(
        content,
        file.content_type,
        f"{owner}/{uuid4()}{extension}",
        evidence,
        name,
    )


# =========================================================
# PROFILE VALIDATORS
# =========================================================

def validate_profile_fields(
    profile: dict,
) -> None:
    """Reject read-only and unsupported editor fields."""

    unsupported = sorted(
        set(profile) - set(ProfileUpdateFields.model_fields)
    )

    if unsupported:
        raise ApiError(
            422,
            "Read-only or unsupported editable fields for ER 1.13: "
            + ", ".join(unsupported)
            + ". Only display_name and avatar are editable; "
            "username and email are read-only.",
        )


def validate_profile_body(
    body: dict,
) -> None:
    """Validate editable fields inside the JSON profile wrapper."""

    if isinstance(body.get("profile"), dict):
        validate_profile_fields(
            body["profile"],
        )


def validate_profile_multipart(
    form: FormData,
) -> None:
    """Reject unsupported banner uploads."""

    if "banner_image" in form:
        raise ApiError(
            422,
            "banner_image is unsupported: ER 1.13 has no banner field.",
        )


def validate_multipart_avatar(
    profile: ProfileUpdateFields,
) -> None:
    """Multipart edits must use a file part; JSON handles avatar removal."""

    if "avatar" in profile.model_fields_set:
        raise ApiError(
            422,
            "Use avatar_image for multipart uploads; "
            "use JSON avatar: null for removal.",
        )


async def json_avatar(
    avatar: ProfileImage | None,
    owner: UUID,
) -> PreparedUpload | None:
    """Verify MIME, declared size, base64 bytes and signature."""

    if avatar is None:
        return None

    prefix, encoded = avatar.dataUrl.split(
        ",",
        1,
    )

    if prefix != f"data:{avatar.type};base64":
        raise ApiError(
            422,
            "Avatar data URL does not match its declared MIME type.",
        )

    try:
        content = base64.b64decode(
            encoded,
            validate=True,
        )

    except (ValueError, binascii.Error) as exc:
        raise ApiError(
            422,
            "Avatar data URL contains invalid base64.",
        ) from exc

    if len(content) != avatar.size:
        raise ApiError(
            422,
            "Avatar decoded size does not match its declared size.",
        )

    file = UploadFile(
        io.BytesIO(content),
        filename=avatar.name,
        headers=Headers(
            {
                "content-type": avatar.type,
            }
        ),
    )

    try:
        return await prepare_upload(
            file,
            owner,
            evidence=False,
        )

    finally:
        await file.close()


async def image_part(
    form: FormData,
    name: str,
    owner: UUID,
) -> PreparedUpload | None:
    """Validate an optional profile image upload."""

    value = form.get(name)

    if value is None:
        return None

    if not isinstance(value, UploadFile):
        raise ApiError(
            422,
            f"{name} must be a file.",
        )

    return await prepare_upload(
        value,
        owner,
        evidence=False,
    )


# =========================================================
# FOUNDER PASSPORT VALIDATORS
# =========================================================

def validate_passport_action(
    action: object,
) -> str:
    """Only draft saves and submissions are accepted."""

    if (
        not isinstance(action, str)
        or action not in ("draft", "submit")
    ):
        raise ApiError(
            422,
            "type must be draft or submit.",
        )

    return action


def validate_passport_submission(
    action: str,
    patch: dict,
    confirmation: PassportSubmissionDetails | None,
    email_verified: bool,
    evidence: list[PreparedUpload],
) -> None:
    """
    Validate a Passport draft or submission.

    For submissions, patch must contain the merged application
    details, including previously saved draft values and retained
    evidence references.
    """

    validate_passport_action(
        action,
    )

    # Drafts may be incomplete.
    if action == "draft":
        return

    # Account email verification is mandatory for submission.
    if not email_verified:
        raise ApiError(
            403,
            "Verify your account email before submitting an application.",
        )

    # Required application fields.
    required_fields = (
        "legal_name",
        "contact_email",
        "country",
        "founder_story",
    )

    missing_fields = []

    for field in required_fields:
        value = patch.get(field)

        if (
            value is None
            or (
                isinstance(value, str)
                and not value.strip()
            )
        ):
            missing_fields.append(field)

    if missing_fields:
        raise ApiError(
            422,
            "Submission requires legal_name, contact_email, country "
            "and founder_story.",
        )

    # Explicit applicant confirmation is mandatory.
    if (
        confirmation is None
        or confirmation.applicant_confirmation is not True
    ):
        raise ApiError(
            422,
            "Explicit applicant confirmation is required.",
        )

    # Evidence can come from newly uploaded files or
    # previously retained references in the merged application.
    retained_references = patch.get(
        "evidence_file_references",
        [],
    )

    if not isinstance(retained_references, list):
        raise ApiError(
            422,
            "Evidence file references must be a list.",
        )

    if not evidence and not retained_references:
        raise ApiError(
            422,
            "Submission requires at least one uploaded or retained evidence file.",
        )


def validate_retained_evidence(
    existing: list[str],
    retained: list[str],
    uploads: list[PreparedUpload],
) -> None:
    """
    Accept only files already attached to this application
    and limit total evidence count.
    """

    if (
        len(retained) != len(set(retained))
        or any(
            reference not in existing
            for reference in retained
        )
    ):
        raise ApiError(
            422,
            "Evidence references must come from this passport's "
            "previously uploaded files.",
        )

    if len(retained) + len(uploads) > 3:
        raise ApiError(
            422,
            "A passport may contain at most three evidence files.",
        )


def validate_evidence_size(
    sizes: list[int],
    uploads: list[PreparedUpload],
) -> None:
    """Enforce the aggregate limit across retained and new evidence."""

    retained_size = sum(sizes)

    uploaded_size = sum(
        len(file.content)
        for file in uploads
    )

    if retained_size + uploaded_size > 2 * MIB:
        raise ApiError(
            422,
            "Combined evidence files may be at most 2 MiB.",
        )


async def evidence_parts(
    form: FormData,
    owner: UUID,
) -> list[PreparedUpload]:
    """Apply evidence limits before uploading any object."""

    files = form.getlist(
        "evidence_files",
    )

    if len(files) > 3:
        raise ApiError(
            422,
            "At most three evidence files are permitted.",
        )

    uploads = []

    for file in files:
        if not isinstance(file, UploadFile):
            raise ApiError(
                422,
                "evidence_files must contain files.",
            )

        uploads.append(
            await prepare_upload(
                file,
                owner,
                evidence=True,
            )
        )

    validate_evidence_size(
        [],
        uploads,
    )

    return uploads
