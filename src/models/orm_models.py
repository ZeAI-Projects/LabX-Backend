from sqlalchemy import Boolean, Column, DateTime, String
from sqlalchemy.dialects.postgresql import JSONB, UUID

from database import base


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
