import uuid
from datetime import datetime

from pydantic import BaseModel

class DashboardUser(BaseModel):
    user_id: uuid.UUID
    full_name: str
    role: str


class DashboardMetric(BaseModel):
    key: str
    title: str
    value: str
    description: str


class ProjectProgress(BaseModel):
    project_id: uuid.UUID
    project_name: str
    assessment_completed: bool
    roadmap_ready: bool
    progress_percentage: float


class DashboardAchievement(BaseModel):
    achievement_id: uuid.UUID
    name: str
    description: str | None
    earned: bool


class DashboardEvent(BaseModel):
    event_id: uuid.UUID
    title: str
    start_date: datetime
    registration_status: str


class RecentActivity(BaseModel):
    activity_id: uuid.UUID
    title: str
    activity_type: str
    created_at: datetime


class DashboardData(BaseModel):
    user: DashboardUser | None
    metrics: list[DashboardMetric]
    project_progress: list[ProjectProgress]
    achievements: list[DashboardAchievement]
    events: list[DashboardEvent]
    recent_activity: list[RecentActivity]


class DashboardResponse(BaseModel):
    status: int
    message: str
    data: DashboardData
    request_id: uuid.UUID
    timestamp: datetime


class ErrorResponse(BaseModel):
    status: int
    message: str
    error: str
    request_id: uuid.UUID
    timestamp: datetime