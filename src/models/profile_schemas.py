"""Typed multipart payloads and response models for the profile contract."""

from datetime import datetime
from typing import Annotated, ClassVar, Generic, Literal, TypeVar
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    HttpUrl,
    StrictBool,
    model_validator,
)

ShortText = Annotated[str, Field(min_length=1, max_length=200)]
Percent = Annotated[int, Field(ge=0, le=100)]
Count = Annotated[int, Field(ge=0)]
WebUrl = Annotated[HttpUrl, Field(max_length=500)]


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    @model_validator(mode="after")
    def reject_disallowed_nulls(self):
        """Distinguish omitted partial-update fields from explicit invalid nulls."""
        nullable = getattr(type(self), "nullable_fields", frozenset())
        for name in self.model_fields_set:
            if getattr(self, name) is None and name not in nullable:
                raise ValueError(f"{name} cannot be null")
        return self


class ProfileLocation(InputModel):
    nullable_fields: ClassVar = frozenset({"city", "state", "country"})
    city: Annotated[str, Field(max_length=200)] | None = None
    state: Annotated[str, Field(max_length=200)] | None = None
    country: Annotated[str, Field(max_length=200)] | None = None


class ExternalPortfolio(InputModel):
    nullable_fields: ClassVar = frozenset({"url"})
    name: ShortText
    url: WebUrl | None


class ProfileUpdateFields(InputModel):
    """Editable profile fields backed by the ER's users table; avatar uses a file part."""

    display_name: Annotated[str, Field(min_length=1, max_length=80)] | None = None
    user_name: Annotated[str, Field(min_length=1, max_length=100, pattern=r"^[A-Za-z0-9_.-]+$")] | None = None
    email: EmailStr | None = None


class FounderPassportApplicationDetails(InputModel):
    nullable_fields: ClassVar = frozenset({"linked_project_id", "portfolio_evidence_url"})
    legal_name: ShortText | None = None
    contact_email: EmailStr | None = None
    city: ShortText | None = None
    country: ShortText | None = None
    linked_project_id: UUID | None = None
    portfolio_evidence_url: WebUrl | None = None
    founder_story: Annotated[str, Field(min_length=1, max_length=10000)] | None = None
    evidence_file_references: Annotated[list[str], Field(max_length=3)] | None = None


class FounderPassportDataFields(FounderPassportApplicationDetails):
    applicant_confirmation: StrictBool | None = None


class FounderPassportDraftPayload(InputModel):
    nullable_fields: ClassVar = frozenset({"passport_details", "draft_details"})
    passport_details: FounderPassportDataFields | None = None
    draft_details: FounderPassportDataFields | None = None


class PassportSubmissionDetails(InputModel):
    applicant_confirmation: StrictBool

    @model_validator(mode="after")
    def require_confirmation(self):
        """A submitted application requires an explicit true boolean."""
        if self.applicant_confirmation is not True:
            raise ValueError("Applicant confirmation is required")
        return self


class ResponseModel(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


class ProfileKpi(ResponseModel):
    projects_count: Count | None = None
    completed_missions: Count | None = None
    earned_badges: Count | None = None
    labx_points: Count | None = None


class SocialSummary(ResponseModel):
    followers_count: Count | None = None
    following_count: Count | None = None


class ProfileDetails(ResponseModel):
    user_uuid: UUID
    display_name: str
    role: str
    has_founder_passport: bool | None
    user_name: str
    avatar_url: str | None
    banner_url: str | None = None
    profile_completion_percent: Percent | None = None
    location: ProfileLocation = Field(default_factory=ProfileLocation)
    social_summary: SocialSummary = Field(default_factory=SocialSummary)
    collaboration_availability: str | None = None
    email: str | None = None
    bio: str | None = None
    social_links: dict[str, str] = Field(default_factory=dict)


class ProfileProject(ResponseModel):
    project_uuid: str
    project_name: str
    domain: str | None
    description: str | None
    project_status: str


class ProfileAchievement(ResponseModel):
    achievement_id: str
    achievement_name: str
    description: str
    icon_url: str | None
    earned_at: datetime | None


class AchievementSummary(ResponseModel):
    total_achievements: Count | None = None
    earned_achievements: list[ProfileAchievement] = Field(default_factory=list)


class ProfileOverview(ResponseModel):
    kpis: ProfileKpi = Field(default_factory=ProfileKpi)
    skills: list[str] = Field(default_factory=list)
    interests: list[str] = Field(default_factory=list)
    goals: str | None = None
    professional_background: str | None = None
    education: str | None = None
    projects: list[ProfileProject] = Field(default_factory=list)
    achievements: AchievementSummary = Field(default_factory=AchievementSummary)
    external_portfolios_url: list[ExternalPortfolio] = Field(default_factory=list)
    project_progression: list[ProfileProject] = Field(default_factory=list)


class ProfileSection(ResponseModel):
    profile_type: Literal["current_user", "external_user"]
    profile_details: ProfileDetails
    overview: ProfileOverview
    profile_availability: Literal["AVAILABLE", "DEMO_PROFILE_UNAVAILABLE"] = "AVAILABLE"


class PassportTimelineEvent(ResponseModel):
    event: str
    description: str
    status: str = "COMPLETED"
    timestamp: datetime


class PassportReviewDetails(ResponseModel):
    reviewed_by: str | None = None
    reviewed_at: datetime | None = None
    comments: list[str] = Field(default_factory=list)


class PassportPreview(ResponseModel):
    display_name: str
    user_name: str
    avatar_url: str | None
    passport_status: str
    passport_issued: bool
    issued_at: datetime | None


class LinkedProjectOption(ResponseModel):
    project_id: str
    project_name: str


class FounderPassportData(ResponseModel):
    passport_id: str | None = None
    founder_id: str
    passport_status: str = "NOT_STARTED"
    draft_status: str | None = "NOT_STARTED"
    submission_status: str = "NOT_SUBMITTED"
    submission_timestamp: datetime | None = None
    review_status: str = "NOT_SUBMITTED"
    completion_percent: Percent = 0
    passport_details: dict | None = None
    draft_details: dict | None = None
    passport_preview: PassportPreview
    review_details: PassportReviewDetails = Field(default_factory=PassportReviewDetails)
    timeline: list[PassportTimelineEvent] = Field(default_factory=list)
    missing_sections: list[str] = Field(default_factory=list)
    linked_project_options: list[LinkedProjectOption] = Field(default_factory=list)
    passport_issued: bool = False
    issued_at: datetime | None = None
    identity_verified: bool = False


class ConsolidatedProfileResponse(ResponseModel):
    profile: ProfileSection
    founder_passport: FounderPassportData


DataType = TypeVar("DataType")


class ApiResponse(ResponseModel, Generic[DataType]):
    status: int
    message: str
    data: DataType
    request_id: UUID
    timestamp: datetime


class ErrorResponse(ResponseModel):
    status: int
    message: str
    error: str
    request_id: UUID
    timestamp: datetime


BinaryFile = Annotated[str, Field(json_schema_extra={"format": "binary"})]


class ProfileUpdateRequest(BaseModel):
    """Multipart documentation; JSON parts are parsed individually at runtime."""

    model_config = ConfigDict(
        json_schema_extra={"anyOf": [{"required": ["profile"]}, {"required": ["founder_passport"]}]}
    )
    profile: ProfileUpdateFields | None = None
    founder_passport: FounderPassportDraftPayload | None = None
    avatar_image: BinaryFile | None = None
    evidence_files: Annotated[list[BinaryFile], Field(max_length=3)] = Field(default_factory=list)


class FounderPassportApplicationRequest(BaseModel):
    passport_details: FounderPassportApplicationDetails
    submission_details: PassportSubmissionDetails
    evidence_files: Annotated[list[BinaryFile], Field(max_length=3)] = Field(default_factory=list)
