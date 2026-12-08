import uuid
from datetime import datetime

from pydantic import BaseModel

from src.models.suggestion_schemas import ResponseMetadata


class ChatSummary(BaseModel):
    chat_uuid: uuid.UUID
    chat_name: str
    description: str | None
    roadmap_uuid: str | None
    created_at: datetime


class ChatPagination(BaseModel):
    page: int
    limit: int
    total_count: int
    total_pages: int


class ChatListData(BaseModel):
    chats: list[ChatSummary]
    pagination: ChatPagination


class ChatListResponse(ResponseMetadata):
    data: ChatListData
