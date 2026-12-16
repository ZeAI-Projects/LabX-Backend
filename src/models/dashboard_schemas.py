
import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict


class DashboardDashboardKPI(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    daily_quest: str | None = None
    labx_points: int
    labx_coins: int | None = None
    global_rank: int | None = None
    domain_rank: int | None = None


class DashboardProjectDetails(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    level: int
    category: str
    current_stage: str | None = None
    next_activity: str | None = None


class DashboardOverallProgress(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    progress_percentage: float


class DashboardMissionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    completed_missions: int
    remaining_missions: int


class DashboardProjectProgression(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    project_id: uuid.UUID
    project_name: str
    project_details: DashboardProjectDetails
    overall_progress: DashboardOverallProgress
    mission_summary: DashboardMissionSummary


class DashboardRoadmapStage(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    stage_uuid: uuid.UUID
    stage_name: str
    status: str
    levels_completed: int
    total_levels: int
    progress_percentage: float


class DashboardRoadmapOverview(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    roadmaps_ready: int | None = None
    total_roadmaps: int
    assessments_in_progress: int
    covered_levels: int
    total_levels: int
    covered_stages: int
    total_stages: int
    stages: list[DashboardRoadmapStage]


class DashboardDashboardAchievement(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    achievement_uuid: uuid.UUID
    name: str
    description: str | None = None
    status: str
    progress_percentage: float
    progress_label: str


class DashboardAchievementsOverview(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    badges_earned: int
    badges_remaining: int
    progress_percentage: float
    items: list[DashboardDashboardAchievement]


class DashboardDashboardEvent(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    event_uuid: uuid.UUID
    event_name: str
    event_type: str
    mode: str
    start_date: date
    registration_status: str


class DashboardEventsList(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    for_you: list[DashboardDashboardEvent]
    my_events: list[DashboardDashboardEvent]


class DashboardEventsOverview(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    events_list: DashboardEventsList


class DashboardDashboardData(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    kpi: DashboardDashboardKPI
    project_progression: DashboardProjectProgression | None = None
    roadmap_overview: DashboardRoadmapOverview
    achievements: DashboardAchievementsOverview
    events_overview: DashboardEventsOverview


class DashboardResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    status: int
    message: str
    data: DashboardDashboardData
    request_id: uuid.UUID
    timestamp: datetime


# --------------------------------------------------
# DASHBOARD REQUEST
# --------------------------------------------------

class DashboardRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    roadmap_uuid: uuid.UUID | None = None
