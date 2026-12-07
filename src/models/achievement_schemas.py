"""Pydantic response schemas for the Achievements API."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


AchievementStatus = Literal["Unearned", "Earned"]
AchievementCategory = Literal[
    "Consistency",
    "Events",
    "General",
    "Missions",
    "Roadmap",
    "Social Interaction",
]


class AchievementKPI(BaseModel):
    """Founder achievement KPI summary."""

    labx_points: int
    total_earned_badges: int
    total_unearned_badges: int


class AchievementItem(BaseModel):
    """Achievement listing item matching the Swagger contract."""

    achievement_uuid: UUID
    achievement_name: str
    description: str
    status: AchievementStatus
    achievement_requirement: str
    current_progress: float
    target_progress: float
    progress_percentage: float = Field(ge=0, le=100)
    progress_unit: str
    earned_at: datetime | None
    category: AchievementCategory


class Pagination(BaseModel):
    """Achievement list pagination metadata."""

    page: int
    limit: int
    total_count: int
    total_pages: int


class AchievementListData(BaseModel):
    """Data payload for the achievements listing response."""

    kpi: AchievementKPI
    achievements: list[AchievementItem]
    pagination: Pagination


class AchievementDetailData(AchievementItem):
    """Data payload for achievement details."""


class AchievementListResponse(BaseModel):
    """Successful list response."""

    status: Literal[200]
    msg: Literal["success"]
    data: AchievementListData
    request_id: UUID
    timestamp: datetime


class AchievementDetailResponse(BaseModel):
    """Successful details response."""

    status: Literal[200]
    msg: Literal["success"]
    data: AchievementDetailData
    request_id: UUID
    timestamp: datetime


class ErrorResponse(BaseModel):
    """Error response matching Swagger error schemas."""

    model_config = ConfigDict(extra="forbid")

    status: int
    error: str
    request_id: UUID
    timestamp: datetime
    message: str
    error_code: str
