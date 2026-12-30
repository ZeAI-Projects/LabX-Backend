
import uuid
from datetime import datetime

from pydantic import BaseModel


class DailyQuestItem(BaseModel):
    """One quest choice returned to the dashboard."""

    quest_uuid: uuid.UUID
    quest_name: str
    duration: str
    reward: int


class DailyQuestListData(BaseModel):
    """Daily Quest list payload."""

    quests: list[DailyQuestItem]


class DailyQuestListResponse(BaseModel):
    """Successful Daily Quest list response."""

    status: int
    message: str
    data: DailyQuestListData
    request_id: uuid.UUID
    timestamp: datetime


class DailyQuestCompletionRequest(BaseModel):
    """Validated request to submit a Daily Quest answer."""

    quest_uuid: uuid.UUID
    quest_description: str


class DailyQuestCompletionResponse(BaseModel):
    """Successful Daily Quest submission response."""

    status: int
    message: str
    data: dict
    request_id: uuid.UUID
    timestamp: datetime
