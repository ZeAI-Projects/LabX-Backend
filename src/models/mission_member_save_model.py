import uuid
from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column
from database import base
from src.models.base import STRING_ARRAY

class MissionMemberSave(base):
    __tablename__ = "mission_member_saves"
    __table_args__ = (UniqueConstraint("mission_assignment_id", name="uq_mission_member_saves_assignment"),)
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    mission_assignment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("mission_assignments.id"), nullable=False)
    submission_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    submission_link_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    document_urls: Mapped[list[str] | None] = mapped_column(STRING_ARRAY, nullable=True)
    saved_at: Mapped[object] = mapped_column(DateTime(timezone=False), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("TRUE"))
