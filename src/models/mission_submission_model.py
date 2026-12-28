import uuid

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from database import base
from src.models.base import STRING_ARRAY, database_now


class MissionSubmission(base):
    __tablename__ = "mission_submissions"
    __table_args__ = (
        UniqueConstraint("roadmap_id", "mission_id", name="uq_mission_submissions_roadmap_mission"),
        CheckConstraint("ai_confidence_score IS NULL OR ai_confidence_score BETWEEN 0 AND 100", name="ck_mission_submissions_ai_confidence"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    roadmap_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("roadmaps.id"), nullable=False)
    mission_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("missions.id"), nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    submission_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    submission_link_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    document_urls: Mapped[list[str] | None] = mapped_column(STRING_ARRAY, nullable=True)
    ai_confidence_score: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True)
    ai_assessment_status: Mapped[str | None] = mapped_column(String(25), nullable=True)
    ai_assessed_at: Mapped[object | None] = mapped_column(DateTime(timezone=False), nullable=True)
    ai_feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    submitted_at: Mapped[object | None] = mapped_column(DateTime(timezone=False), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("TRUE"))
    created_at: Mapped[object] = mapped_column(DateTime(timezone=False), default=database_now, nullable=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    modified_at: Mapped[object | None] = mapped_column(DateTime(timezone=False), nullable=True)
    modified_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
