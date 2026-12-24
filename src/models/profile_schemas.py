
"""Profile wire contract, restricted to fields supported by ER 1.13."""

from datetime import datetime
from typing import Annotated, ClassVar, Literal
from uuid import UUID

from pydantic import Field, StrictInt

from src.models.common_schemas import BinaryFile, Count, InputModel, Percent, ResponseModel


class ProfileImage(InputModel):
    name: Annotated[str, Field(min_length=1, max_length=180)]
    type: Literal["image/png", "image/jpeg"]
    size: Annotated[StrictInt, Field(ge=1, le=524288)]
    dataUrl: Annotated[str, Field(pattern=r"^data:image/(png|jpeg);base64,", max_length=700000)]


class ProfileUpdateFields(InputModel):
    """Username/email are read-only; unsupported editor fields fail validation."""

    nullable_fields: ClassVar = frozenset({"avatar"})
    display_name: Annotated[str, Field(min_length=1, max_length=80)] | None = None
    avatar: ProfileImage | None = None


class ProfileUpdateRequest(InputModel):
    profile: ProfileUpdateFields


class ProfileMultipartFields(InputModel):
    display_name: Annotated[str, Field(min_length=1, max_length=80)] | None = None


class ProfileMultipartRequest(InputModel):
    profile: ProfileMultipartFields
    avatar_image: BinaryFile | None = None


class ProfileLocation(ResponseModel):
    city: str | None = None
    state: str | None = None
    country: str | None = None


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
    public_email: str | None = None
    fundraising_status: str | None = None
    social_links: dict[str, str] = Field(default_factory=dict)


class ProfileKpi(ResponseModel):
    projects_count: Count | None = None
    completed_missions: Count | None = None
    earned_badges: Count | None = None
    labx_points: Count | None = None


class ProfileProjectProgression(ResponseModel):
    project_uuid: UUID
    name: str
    domain: str
    stage: str
    level: Count
    approved_missions: Count
    completed_percentage: Percent


class ProfileAchievement(ResponseModel):
    achievement_id: UUID
    achievement_name: str
    description: str
    icon_url: str | None
    earned_at: datetime | None


class AchievementSummary(ResponseModel):
    total_achievements: Count | None = None
    earned_achievements: list[ProfileAchievement] = Field(default_factory=list)


class ProfileOverview(ResponseModel):
    kpi: ProfileKpi = Field(default_factory=ProfileKpi)
    skills: list[str] = Field(default_factory=list)
    interests: list[str] = Field(default_factory=list)
    goals: str | None = None
    professional_background: str | None = None
    education: str | None = None
    project_progression: list[ProfileProjectProgression] = Field(default_factory=list)
    achievements: AchievementSummary = Field(default_factory=AchievementSummary)
    external_portfolios_url: list[dict[str, str]] = Field(default_factory=list)


class ProfileReadData(ResponseModel):
    profileType: Literal["SELF", "OTHER"]
    profile_details: ProfileDetails
    overview: ProfileOverview
    profileAvailability: Literal["AVAILABLE", "DEMO_PROFILE_UNAVAILABLE"] = "AVAILABLE"
