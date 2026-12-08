import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from src.models.suggestion_schemas import ResponseMetadata


class MissionAction(BaseModel):
    type: str
    label: str
    roadmap_uuid: str
    mission_uuid: str


class ChatConversationMessage(BaseModel):
    chat_conversation_uuid: uuid.UUID
    order: int
    role: Literal["user", "bot"]
    chat_message: str
    timestamp: datetime
    actions: list[MissionAction] | None = None


class ChatDetail(BaseModel):
    chat_uuid: uuid.UUID
    chat_name: str
    description: str | None = None
    roadmap_uuid: str | None
    created_at: datetime
    chat_conversation: list[ChatConversationMessage]


class ChatDetailData(BaseModel):
    chats: ChatDetail


class ChatDetailResponse(ResponseMetadata):
    data: ChatDetailData
