"""Validation helpers and query enums for Achievements endpoints."""

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class AchievementStatusFilter(str, Enum):
    """Supported achievement status filters."""

    EARNED = "Earned"
    UNEARNED = "Unearned"


class AchievementCategoryFilter(str, Enum):
    """Supported achievement category filters."""

    CONSISTENCY = "Consistency"
    EVENTS = "Events"
    GENERAL = "General"
    MISSIONS = "Missions"
    ROADMAP = "Roadmap"
    SOCIAL_INTERACTION = "Social Interaction"


class AchievementSort(str, Enum):
    """Supported achievement ordering options."""

    HIGHEST_PROGRESS = "highest_progress"
    NAME_ASC = "name_asc"
    RECENTLY_EARNED = "recently_earned"
    NAME_DESC = "name_desc"


class AchievementListQuery(BaseModel):
    """Validated list query values."""

    model_config = ConfigDict(extra="forbid")

    status: AchievementStatusFilter | None = None
    search: str | None = None
    category: AchievementCategoryFilter | None = None
    sort: AchievementSort | None = None
    page: int = Field(default=1, ge=1)
    limit: int = Field(default=10, ge=1)
