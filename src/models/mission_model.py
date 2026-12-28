import uuid
from typing import Any

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, SmallInteger, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from database import base
from src.models.base import database_now


class Mission(base):
    __tablename__ = "missions"
    __table_args__ = (
        CheckConstraint("max_attempts > 0", name="ck_missions_max_attempts_positive"),
        CheckConstraint("allocated_labx_point >= 0", name="ck_missions_allocated_labx_point_nonnegative"),
        CheckConstraint("mission_order > 0", name="ck_missions_mission_order_positive"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    level_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("levels.id"), nullable=False)
    domain_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("domains.id"), nullable=False)
    submission_assessment_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    mission_title: Mapped[str] = mapped_column(String(255), nullable=False)
    mission_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    instructions: Mapped[str | None] = mapped_column(Text, nullable=True)
    expected_deliverable: Mapped[str | None] = mapped_column(Text, nullable=True)
    difficulty: Mapped[str] = mapped_column(String(50), nullable=False)
    mission_type: Mapped[str] = mapped_column(String(25), nullable=False, server_default=text("'CORE'"))
    submission_type: Mapped[str | None] = mapped_column(String(30), nullable=True)
    max_attempts: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default=text("3"))
    allocated_labx_point: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    ai_generation_context: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    due_date: Mapped[object | None] = mapped_column(DateTime(timezone=False), nullable=True)
    mission_order: Mapped[int] = mapped_column(Integer, nullable=False)
    resource_links: Mapped[list[Any] | dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    attachment: Mapped[list[Any] | dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    ai_generated: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("FALSE"))
    is_archived: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("FALSE"))
    is_seed_data: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("FALSE"))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("TRUE"))
    created_at: Mapped[object] = mapped_column(DateTime(timezone=False), default=database_now, nullable=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    modified_at: Mapped[object | None] = mapped_column(DateTime(timezone=False), nullable=True)
    modified_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
