
import uuid
from datetime import date, datetime

from pydantic import BaseModel


class DashboardDashboardKPI(BaseModel):
    # labx_coins is null until the ER/live schema confirms a source column.
    daily_quest: str | None = None
    labx_points: int
    labx_coins: int | None = None
    global_rank: int | None = None
    domain_rank: int | None = None


class DashboardProjectDetails(BaseModel):
    level: int
    category: str
    current_stage: str | None = None
    next_activity: str | None = None


class DashboardOverallProgress(BaseModel):
    progress_percentage: float


class DashboardMissionSummary(BaseModel):
    completed_missions: int
    remaining_missions: int


class DashboardProjectProgression(BaseModel):
    project_id: uuid.UUID
    project_name: str
    project_details: DashboardProjectDetails
    overall_progress: DashboardOverallProgress
    mission_summary: DashboardMissionSummary


class DashboardRoadmapStage(BaseModel):
    stage_uuid: uuid.UUID
    stage_name: str
    status: str
    levels_completed: int
    total_levels: int
    progress_percentage: float


class DashboardRoadmapOverview(BaseModel):
    roadmaps_ready: int | None = None
    total_roadmaps: int
    assessments_in_progress: int
    covered_levels: int
    total_levels: int
    covered_stages: int
    total_stages: int
    stages: list[DashboardRoadmapStage]


class DashboardDashboardAchievement(BaseModel):
    achievement_uuid: uuid.UUID
    name: str
    description: str | None = None
    status: str
    progress_percentage: float
    progress_label: str


class DashboardAchievementsOverview(BaseModel):
    badges_earned: int
    badges_remaining: int
    progress_percentage: float
    items: list[DashboardDashboardAchievement]


class DashboardDashboardEvent(BaseModel):
    event_uuid: uuid.UUID
    event_name: str
    event_type: str
    mode: str
    start_date: date
    registration_status: str


class DashboardEventsList(BaseModel):
    for_you: list[DashboardDashboardEvent]
    my_events: list[DashboardDashboardEvent]


class DashboardEventsOverview(BaseModel):
    events_list: DashboardEventsList


class DashboardDashboardData(BaseModel):
    kpi: DashboardDashboardKPI
    project_progression: DashboardProjectProgression | None = None
    roadmap_overview: DashboardRoadmapOverview
    achievements: DashboardAchievementsOverview
    events_overview: DashboardEventsOverview


class DashboardResponse(BaseModel):
    status: int
    message: str
    data: DashboardDashboardData
    request_id: uuid.UUID
    timestamp: datetime


class ErrorResponse(BaseModel):
    status: int
    message: str
    error: str
    request_id: uuid.UUID
    timestamp: datetime


class DailyQuestItem(BaseModel):
    quest_uuid: uuid.UUID
    quest_name: str
    duration: str
    reward: int


class DailyQuestListData(BaseModel):
    quests: list[DailyQuestItem]


class DailyQuestListResponse(BaseModel):
    status: int
    message: str
    data: DailyQuestListData
    request_id: uuid.UUID
    timestamp: datetime


class DailyQuestCompletionRequest(BaseModel):
    quest_uuid: uuid.UUID
    quest_description: str


class DailyQuestCompletionResponse(BaseModel):
    status: int
    message: str
    data: dict
    request_id: uuid.UUID
    timestamp: datetime
