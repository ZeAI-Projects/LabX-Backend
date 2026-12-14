"""Input and output models for GET /api/v1/leaderboard."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field

from src.utils.api_errors import utc_now
from src.validators.leaderboard_validations import (
    clean_search,
    unique_domains,
    validate_level,
)


class LeaderboardQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    leaderboard_scope: Literal["global", "domain"] = "global"
    type: Literal["labx", "labx_pulse"] = "labx"
    domain: Annotated[list[UUID] | None, AfterValidator(unique_domains)] = Field(
        None,
        min_length=1,
        json_schema_extra={"uniqueItems": True},
        description="Repeat domain for any of your assessed roadmap domain UUIDs.",
    )
    stage: Literal["Discover", "Validate", "Build", "Launch", "Grow"] | None = None
    level: Annotated[int | None, BeforeValidator(validate_level)] = Field(
        None, ge=1, description="Level number within the stage."
    )
    search: Annotated[str | None, AfterValidator(clean_search)] = Field(
        None, max_length=100, description="Name or username substring."
    )

    @property
    def is_filtered(self) -> bool:
        """Selecting a scope or ranking type does not hide the KPI cards."""
        return bool(self.domain or self.stage or self.level or self.search)


class Founder(BaseModel):
    id: UUID
    name: str
    username: str


class LeaderboardItem(BaseModel):
    rank: int = Field(ge=1)
    global_rank: int = Field(ge=1, description="Unfiltered global LabX points rank.")
    founder: Founder
    domain: str | None
    stage: str | None
    level: str | None
    points: int = Field(ge=0)
    is_current_user: bool


class PulseItem(LeaderboardItem):
    current_streak_days: int = Field(ge=0)
    completed_missions: int = Field(ge=0)


class LeaderboardRankings(BaseModel):
    items: list[PulseItem | LeaderboardItem]
    total_items: int = Field(ge=0)


class LeaderboardKpi(BaseModel):
    ranked_founders: int = Field(ge=0)
    current_rank: int | None = Field(ge=1)
    leading_labx_score: int = Field(ge=0)
    your_labx_points: int = Field(ge=0)


class FilteredLeaderboard(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rankings: LeaderboardRankings


class LeaderboardOverview(FilteredLeaderboard):
    kpi: LeaderboardKpi


class ResponseMetadata(BaseModel):
    request_id: UUID
    timestamp: datetime = Field(default_factory=utc_now)


class LeaderboardResponse(ResponseMetadata):
    status: Literal["success"] = "success"
    message: str = "Leaderboard retrieved successfully."
    data: LeaderboardOverview | FilteredLeaderboard


class ErrorDetail(BaseModel):
    field: str
    reason: str


class ErrorInfo(BaseModel):
    code: str
    details: list[ErrorDetail] = Field(default_factory=list)


class LeaderboardError(ResponseMetadata):
    status: Literal["error"] = "error"
    message: str
    error: ErrorInfo
