import uuid
from sqlalchemy import Boolean, ForeignKey, String, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column
from database import base

class FounderAssessment(base):
    __tablename__ = "founder_assessments"
    __table_args__ = (UniqueConstraint("user_id", "assessment_id", "assessment_option_id", name="uq_founder_assessments_answer"),)
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    assessment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("assessments.id"), nullable=False)
    assessment_option_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("assessment_options.id"), nullable=True)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    ai_result: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    assessment_status: Mapped[str] = mapped_column(String(25), nullable=False, server_default=text("'DRAFT'"))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("TRUE"))
