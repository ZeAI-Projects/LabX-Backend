import uuid

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, String, Text, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from database import base
from src.models.base import database_now


class Roadmap(base):
    __tablename__ = "roadmaps"
    __table_args__ = (
        CheckConstraint("roadmap_type IN ('BUSINESS','TECHNICAL')", name="ck_roadmaps_roadmap_type"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    domain_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("domains.id"), nullable=False)
    roadmap_name: Mapped[str] = mapped_column(String(200), nullable=False)
    roadmap_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    roadmap_type: Mapped[str] = mapped_column(String(20), nullable=False, server_default=text("'BUSINESS'"))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("TRUE"))
    created_at: Mapped[object] = mapped_column(DateTime(timezone=False), default=database_now, nullable=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    modified_at: Mapped[object | None] = mapped_column(DateTime(timezone=False), nullable=True)
    modified_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
