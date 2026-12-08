import uuid
from datetime import datetime

from pydantic import BaseModel


class ResponseMetadata(BaseModel):
    status: int
    message: str
    request_id: uuid.UUID
    timestamp: datetime


class SuggestionResponseItem(BaseModel):
    suggestion_uuid: uuid.UUID
    chat_name: str


class SuggestionsData(BaseModel):
    suggestions: list[SuggestionResponseItem]


class SuggestionsResponse(ResponseMetadata):
    data: SuggestionsData


class ErrorResponse(ResponseMetadata):
    error: str
