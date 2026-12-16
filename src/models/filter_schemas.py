"""Query and response contracts for GET /api/v1/filter."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from src.models.common_schemas import ResponseMetadata, ResponseModel
from src.validators.validator import unique_domains


class FilterQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_uuid: UUID | None = Field(
        None,
        description="Fetch this founder's roadmaps when supplied; otherwise return an empty list. "
        "Must match the authenticated founder.",
    )
    leaderboard_scope: Literal["global", "domain"] = "global"
    domain: Annotated[list[UUID] | None, AfterValidator(unique_domains)] = Field(
        None,
        min_length=1,
        json_schema_extra={"uniqueItems": True},
        description="Repeat domain for active domain catalog UUIDs in either scope.",
    )
    stage: Literal["Discover", "Validate", "Build", "Launch", "Grow"] | None = Field(
        None,
        description="Limit leaderboard level choices to this stage.",
    )


class FilterOption(ResponseModel):
    value: str
    label: str


class FilterStatusOption(ResponseModel):
    id: str
    status: str


class RoadmapFilterOption(ResponseModel):
    roadmap_uuid: UUID
    roadmap_name: str


class ProjectFilterOption(ResponseModel):
    uuid: UUID
    roadmap_name: str


class DomainFilterOption(ResponseModel):
    id: UUID
    domain_name: str


class RoleFilterOption(ResponseModel):
    uuid: UUID
    role: str


class FounderFilterOption(ResponseModel):
    uuid: UUID
    full_name: str


class StageFilterOption(ResponseModel):
    stage_uuid: UUID
    stage: str


class LevelFilterOption(ResponseModel):
    level_uuid: UUID
    level: str


class LeaderboardDomainFilterOption(ResponseModel):
    value: UUID
    label: str


class LeaderboardLevelFilterOption(ResponseModel):
    value: int = Field(ge=1)
    label: str


class EventFilterOptions(ResponseModel):
    categories: list[FilterOption]
    formats: list[FilterOption]
    sort_options: list[FilterOption]
    locations: list[FilterOption]
    eligibility: list[FilterOption]
    fee: list[FilterOption]
    prizes_and_benefits: list[FilterOption]
    sponsorship: list[FilterOption]


class AchievementFilterOptions(ResponseModel):
    statuses: list[FilterOption]
    categories: list[FilterOption]
    sort_options: list[FilterOption]


class ProfileFilterOptions(ResponseModel):
    collaboration_availability: list[FilterOption]
    fundraising_status: list[FilterOption]


class LeaderboardFilterOptions(ResponseModel):
    types: list[FilterOption]
    scopes: list[FilterOption]
    domains: list[LeaderboardDomainFilterOption]
    stages: list[FilterOption]
    levels: list[LeaderboardLevelFilterOption]


class FilterOptionsData(ResponseModel):
    roadmap: list[RoadmapFilterOption]
    my_roadmap_status: list[FilterStatusOption]
    domains: list[DomainFilterOption]
    joined_member_status: list[FilterStatusOption]
    projects: list[ProjectFilterOption]
    role: list[RoleFilterOption]
    founders: list[FounderFilterOption]
    sent_request_status: list[FilterStatusOption]
    stages: list[StageFilterOption]
    levels: list[LevelFilterOption]
    events: EventFilterOptions
    achievements: AchievementFilterOptions
    profile: ProfileFilterOptions
    leaderboard: LeaderboardFilterOptions


class FilterResponse(ResponseMetadata):
    status: Literal["success"] = "success"
    message: str = "Filter options retrieved successfully."
    data: FilterOptionsData
