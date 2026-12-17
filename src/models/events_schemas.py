import uuid
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


def openapi_request_body(model: type[BaseModel]) -> dict[str, Any]:
    schema = model.model_json_schema(mode="validation")
    definitions = schema.pop("$defs", {})

    def inline_references(value: Any) -> Any:
        if isinstance(value, dict):
            reference = value.get("$ref")
            if isinstance(reference, str) and reference.startswith("#/$defs/"):
                name = reference.rsplit("/", 1)[-1]
                resolved = inline_references(definitions[name])
                siblings = {
                    key: inline_references(item)
                    for key, item in value.items()
                    if key != "$ref"
                }
                return {**resolved, **siblings}
            return {
                key: inline_references(item)
                for key, item in value.items()
            }
        if isinstance(value, list):
            return [inline_references(item) for item in value]
        return value

    return {
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {
                    "schema": inline_references(schema),
                }
            },
        }
    }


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
