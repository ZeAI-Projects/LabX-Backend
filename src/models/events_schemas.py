import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class EventsErrorEnvelope(BaseModel):
    status: int
    message: str
    error: dict
    request_id: uuid.UUID
    timestamp: datetime


class EventsRegistrationRequest(BaseModel):
    event_uuid: uuid.UUID

    model_config = ConfigDict(extra="forbid")


class EventsRegistrationData(BaseModel):
    event_uuid: uuid.UUID


class EventsSavedRequest(BaseModel):
    event_uuid: uuid.UUID
    user_id: str
    is_saved: bool

    model_config = ConfigDict(extra="forbid")


class EventsSavedData(BaseModel):
    event_uuid: uuid.UUID
    is_saved: bool
    saved_at: datetime | None = None


class EventsEventFilters(BaseModel):
    category: str | None = None
    format: str | None = None
    sort_by: Literal["soonest_first"] = "soonest_first"
    location: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    eligibility: str | None = None
    fee: str | None = None
    prizes_and_benefits: str | None = None
    sponsorship: str | None = None

    model_config = ConfigDict(extra="forbid")


class EventsEventListPaginationRequest(BaseModel):
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=10, ge=1, le=100)

    model_config = ConfigDict(extra="forbid")


class EventsEventListRequest(BaseModel):
    scope: Literal[
        "UPCOMING",
        "ONGOING",
        "MY_EVENTS",
        "SAVED",
        "PAST_HISTORY",
        "COMPLETED_EVENTS",
    ]
    search: str = Field(max_length=200)
    filters: EventsEventFilters
    pagination: EventsEventListPaginationRequest

    model_config = ConfigDict(extra="forbid")
