import uuid
from datetime import datetime
from typing import Annotated, Literal, Union

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictInt,
    field_validator,
)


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
    user_id: uuid.UUID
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
