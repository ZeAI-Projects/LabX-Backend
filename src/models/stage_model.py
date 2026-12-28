import uuid

from sqlalchemy import Boolean, CheckConstraint, DateTime, SmallInteger, String, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from database import base
from src.models.base import database_now


class Stage(base):
    __tablename__ = "stages"
    __table_args__ = (
        UniqueConstraint("stage_name", name="uq_stages_stage_name"),
        UniqueConstraint("stage_order", name="uq_stages_stage_order"),
        CheckConstraint("stage_order > 0", name="ck_stages_stage_order_positive"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    stage_name: Mapped[str] = mapped_column(String(100), nullable=False)
    stage_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    stage_order: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("TRUE"))
    created_at: Mapped[object] = mapped_column(DateTime(timezone=False), default=database_now, nullable=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    modified_at: Mapped[object | None] = mapped_column(DateTime(timezone=False), nullable=True)
    modified_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
