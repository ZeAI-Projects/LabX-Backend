import uuid

from pydantic import BaseModel

from src.models.suggestion_schemas import ResponseMetadata


class ChatDeleteData(BaseModel):
    chat_uuid: uuid.UUID
    deleted: bool


class ChatDeleteResponse(ResponseMetadata):
    data: ChatDeleteData
