"""Founder Passport mapping from ER 1.13."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from database.database import base
from src.models.base import ER_ENUM, JSON_VALUE, STRING_ARRAY, AuditColumns


class FounderPassport(AuditColumns, base):
    __tablename__ = "founder_passports"
    __table_args__ = (
        UniqueConstraint("user_id", "application_number"),
        CheckConstraint("application_number > 0"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    admin_id: Mapped[UUID | None] = mapped_column(Uuid)
    application_number: Mapped[int] = mapped_column(SmallInteger, default=1)
    application_details: Mapped[dict] = mapped_column(JSON_VALUE, default=dict)
    document_urls: Mapped[list | None] = mapped_column(STRING_ARRAY)
    application_status: Mapped[str] = mapped_column(ER_ENUM, default="DRAFT")
    review_feedback: Mapped[str | None] = mapped_column(Text)
    interview_at: Mapped[datetime | None] = mapped_column(DateTime)
    interview_held_at: Mapped[datetime | None] = mapped_column(DateTime)
    interview_status: Mapped[str | None] = mapped_column(String(25))
    issued_at: Mapped[datetime | None] = mapped_column(DateTime)
    is_issued: Mapped[bool] = mapped_column(Boolean, default=False)
