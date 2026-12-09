import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, StrictStr, field_validator

from src.models.suggestion_schemas import ResponseMetadata


class ChatRenameRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: uuid.UUID
    chat_name: StrictStr = Field(min_length=1)

    @field_validator("chat_name")
    @classmethod
    def chat_name_must_not_be_whitespace(cls, value: str) -> str:
        """Reject names containing only whitespace without trimming valid input."""
        if not value.strip():
            raise ValueError("chat_name must not be empty or whitespace.")
        return value


class ChatRenameSummary(BaseModel):
    chat_uuid: uuid.UUID
    chat_name: str
    description: str | None = None
    roadmap_uuid: str | None
    created_at: datetime


class ChatRenameData(BaseModel):
    chats: ChatRenameSummary


class ChatRenameResponse(ResponseMetadata):
    data: ChatRenameData
