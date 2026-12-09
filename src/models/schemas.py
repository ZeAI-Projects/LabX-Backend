import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class EmployeeResponse(BaseModel):
    employee_id: uuid.UUID
    first_name: str
    last_name: str | None
    email: str
    salary: Decimal | None
    joining_date: date | None
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class AchievementItem(BaseModel):
    achievement_uuid: uuid.UUID
    achievement_name: str
    description: str
    status: str
    achievement_requirement: str
    current_progress: float
    target_progress: float
    progress_percentage: float
    progress_unit: str
    earned_at: datetime | None = None
    category: str | None = None


class AchievementKPI(BaseModel):
    labx_points: int
    total_earned_badges: int
    total_unearned_badges: int


class AchievementPagination(BaseModel):
    page: int
    limit: int
    total_count: int
    total_pages: int