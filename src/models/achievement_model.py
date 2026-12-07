"""Typed records returned by the Achievements repository."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID


@dataclass(frozen=True)
class AchievementRecord:
    """Achievement fields read from ``public.achievements``."""

    achievement_uuid: UUID
    achievement_name: str
    description: str
    criteria: dict[str, Any]
    reward_points: int


@dataclass(frozen=True)
class UserAchievementRecord:
    """Award relationship fields read from ``public.user_achievements``."""

    achievement_uuid: UUID
    awarded_at: datetime | None
