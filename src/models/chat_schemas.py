import uuid
from datetime import datetime
from typing import Annotated, Literal, Union

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictInt,
    StrictStr,
    field_validator,
)
from sqlalchemy import Boolean, Column, DateTime, String
from sqlalchemy.dialects.postgresql import JSONB, UUID

from database import base


# ============================================================
# CHAT SQLALCHEMY ORM MODELS
# ============================================================

class ChatSession(base):
    __tablename__ = "chat_sessions"
    __table_args__ = {"schema": "public"}

    id = Column(UUID(as_uuid=True), primary_key=True)
    user_id = Column(UUID(as_uuid=True), nullable=False)
    chat_name = Column(String, nullable=False)
    chat_description = Column(String)
    context = Column(JSONB, nullable=False)
    roadmap_id = Column(UUID(as_uuid=True))
    last_message_at = Column(DateTime(timezone=True), nullable=False)
    is_active = Column(Boolean, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False)
    created_by = Column(UUID(as_uuid=True), nullable=False)
    modified_at = Column(DateTime(timezone=True), nullable=False)
    modified_by = Column(UUID(as_uuid=True), nullable=False)


class User(base):
    __tablename__ = "users"
    __table_args__ = {"schema": "public"}

    id = Column(UUID(as_uuid=True), primary_key=True)
    is_active = Column(Boolean, nullable=False)


class Roadmap(base):
    __tablename__ = "roadmaps"
    __table_args__ = {"schema": "public"}

    id = Column(UUID(as_uuid=True), primary_key=True)
    user_id = Column(UUID(as_uuid=True), nullable=False)
    is_active = Column(Boolean, nullable=False)


class ChatSuggestion(base):
    __tablename__ = "chat_suggestions"
    __table_args__ = {"schema": "public"}

    id = Column(UUID(as_uuid=True), primary_key=True)
    chat_name = Column(String, nullable=False)
    is_active = Column(Boolean, nullable=False)


# ============================================================
# SHARED CHAT RESPONSE METADATA
# ============================================================

class ResponseMetadata(BaseModel):
    status: int
    message: str
    timestamp: datetime


class ErrorResponse(ResponseMetadata):
    error: str


# ============================================================
# API FOR FETCHING CHAT LIST
# ============================================================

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


# ============================================================
# API FOR FETCHING CHAT DETAILS
# ============================================================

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


# ============================================================
# API FOR CREATING OR UPDATING A CHAT
# ============================================================

class ChatWriteModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class MissionActionInput(ChatWriteModel):
    type: Literal["open_current_mission"]
    label: str
    roadmap_uuid: str
    mission_uuid: str


class ChatConversationInputMessage(ChatWriteModel):
    chat_conversation_uuid: uuid.UUID | None = None
    order: StrictInt = Field(gt=0)
    role: Literal["user", "bot"]
    chat_message: str = Field(min_length=1)
    timestamp: datetime
    actions: list[MissionActionInput] | None = None

    @field_validator("chat_message")
    @classmethod
    def message_must_not_be_whitespace(cls, value: str) -> str:
        """Reject messages containing only whitespace."""
        if not value.strip():
            raise ValueError("chat_message must not be empty or whitespace.")
        return value

    @field_validator("timestamp")
    @classmethod
    def timestamp_must_include_timezone(cls, value: datetime) -> datetime:
        """Require timestamps to identify an unambiguous timezone."""
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("timestamp must include timezone information")
        return value


class ConversationRequest(ChatWriteModel):
    chat_conversation: list[ChatConversationInputMessage] = Field(min_length=1)

    @field_validator("chat_conversation")
    @classmethod
    def conversation_orders_and_ids_must_be_unique(
        cls, messages: list[ChatConversationInputMessage]
    ) -> list[ChatConversationInputMessage]:
        """Reject duplicate order values and client-supplied message IDs."""
        orders = [message.order for message in messages]
        if len(orders) != len(set(orders)):
            raise ValueError("conversation order values must be unique")

        message_ids = [
            message.chat_conversation_uuid
            for message in messages
            if message.chat_conversation_uuid is not None
        ]
        if len(message_ids) != len(set(message_ids)):
            raise ValueError("chat_conversation_uuid values must be unique")
        return messages


class SuggestedChatRequest(ConversationRequest):
    chat_type: Literal["suggested_chat"]
    chat_name: str = Field(min_length=1)
    description: str | None = None
    roadmap_uuid: uuid.UUID | None = None


class NewChatRequest(ConversationRequest):
    chat_type: Literal["new_chat"]
    chat_name: str | None = Field(default=None, min_length=1)
    description: str | None = None
    roadmap_uuid: uuid.UUID | None = None


class ExistingChatRequest(ConversationRequest):
    chat_type: Literal["existing"]
    chat_uuid: uuid.UUID
    chat_name: str = Field(min_length=1)
    roadmap_uuid: uuid.UUID | None = None


ChatCreateOrUpdateRequest = Annotated[
    Union[SuggestedChatRequest, NewChatRequest, ExistingChatRequest],
    Field(discriminator="chat_type"),
]


# ============================================================
# API FOR RENAMING A CHAT
# ============================================================

class ChatRenameRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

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


# ============================================================
# API FOR DELETING A CHAT
# ============================================================

class ChatDeleteData(BaseModel):
    chat_uuid: uuid.UUID
    deleted: bool


class ChatDeleteResponse(ResponseMetadata):
    data: ChatDeleteData


# ============================================================
# API FOR FETCHING CHAT SUGGESTIONS
# ============================================================

class SuggestionResponseItem(BaseModel):
    suggestion_uuid: uuid.UUID
    chat_name: str


class SuggestionsData(BaseModel):
    suggestions: list[SuggestionResponseItem]


class SuggestionsResponse(ResponseMetadata):
    data: SuggestionsData
