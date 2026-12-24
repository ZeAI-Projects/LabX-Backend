
"""Founder Passport save/read schemas from the supplied unified OpenAPI."""

from datetime import datetime
from typing import Annotated, ClassVar, Literal
from uuid import UUID

from pydantic import (
    ConfigDict,
    EmailStr,
    Field,
    HttpUrl,
    StrictBool,
    model_validator,
)

from src.models.common_schemas import (
    BinaryFile,
    InputModel,
    ResponseModel,
)


# --------------------------------------------------
# FOUNDER PASSPORT REQUEST SCHEMAS
# --------------------------------------------------

class FounderPassportApplicationDetails(InputModel):
    model_config = ConfigDict(extra="forbid")

    nullable_fields: ClassVar = frozenset({
        "linked_project_id",
        "portfolio_evidence_url",
    })

    legal_name: Annotated[str, Field(max_length=120)] | None = None
    contact_email: Annotated[EmailStr, Field(max_length=254)] | None = None
    city: Annotated[str, Field(max_length=100)] | None = None
    country: Annotated[str, Field(max_length=100)] | None = None

    linked_project_id: UUID | None = None

    portfolio_evidence_url: (
        Annotated[HttpUrl, Field(max_length=2048)] | None
    ) = None

    founder_story: Annotated[str, Field(max_length=3000)] | None = None

    evidence_file_references: (
        Annotated[
            list[Annotated[str, Field(min_length=1)]],
            Field(max_length=3),
        ]
        | None
    ) = None

    @model_validator(mode="after")
    def unique_references(self):
        """The retained file list cannot include duplicates."""
        references = self.evidence_file_references or []

        if len(references) != len(set(references)):
            raise ValueError("Evidence references must be unique")

        return self


class PassportSubmissionDetails(InputModel):
    model_config = ConfigDict(extra="forbid")

    applicant_confirmation: StrictBool


class FounderPassportApplicationRequest(InputModel):
    """Multipart documentation; submission rules are enforced by the service."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["draft", "submit"] = Field(
        description=(
            "draft saves a partial application (200); "
            "submit sends a completed application (202)."
        )
    )

    passport_details: FounderPassportApplicationDetails | None = None

    submission_details: PassportSubmissionDetails | None = None

    evidence_files: (
        Annotated[
            list[BinaryFile],
            Field(min_length=1, max_length=3),
        ]
        | None
    ) = Field(
        default=None,
        description=(
            "PDF/PNG/JPEG, at most 1 MiB each and 2 MiB combined, "
            "including retained evidence. Submissions require at least "
            "one upload or retained evidence_file_references entry."
        ),
    )


# --------------------------------------------------
# FOUNDER PASSPORT RESPONSE SCHEMAS
# --------------------------------------------------

class FounderPassportActionResult(ResponseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: UUID


class PassportTimelineEvent(ResponseModel):
    model_config = ConfigDict(from_attributes=True)

    event: str
    description: str
    status: str = "COMPLETED"
    timestamp: datetime


class EvidenceFile(ResponseModel):
    model_config = ConfigDict(from_attributes=True)

    reference: str
    file_name: str
    download_url: str


class PassportSavedDetails(FounderPassportApplicationDetails):
    model_config = ConfigDict(from_attributes=True)

    applicant_confirmation: StrictBool | None = None
    evidence_files: list[EvidenceFile] | None = None


class LinkedProjectOption(ResponseModel):
    model_config = ConfigDict(from_attributes=True)

    project_id: UUID
    project_name: str


class FounderPassportInformation(ResponseModel):
    model_config = ConfigDict(from_attributes=True)

    display_name: str
    user_name: str
    passport_issued: bool
    passport_number: str | None = None
    issued_at: datetime | None = None


class FounderPassportReadApplication(ResponseModel):
    model_config = ConfigDict(from_attributes=True)

    status: Literal[
        "not_applied",
        "draft",
        "submitted",
        "under_review",
        "more_info",
        "eligible",
        "interview_scheduled",
        "interview_complete",
        "approved",
        "rejected",
        "renewal_due",
    ]

    cycle: Annotated[int, Field(ge=1)] = 1

    details: PassportSavedDetails

    linked_project_options: list[LinkedProjectOption] = Field(
        default_factory=list
    )


class FounderPassportApplicationTime(ResponseModel):
    model_config = ConfigDict(from_attributes=True)

    draft_saved_at: datetime | None = None
    submitted_at: datetime | None = None

    timeline: list[PassportTimelineEvent] = Field(
        default_factory=list
    )


class FounderPassportReadData(ResponseModel):
    model_config = ConfigDict(from_attributes=True)

    passport_information: FounderPassportInformation
    application: FounderPassportReadApplication
    application_time: FounderPassportApplicationTime
