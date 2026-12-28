import uuid
from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, Time, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column
from database import base

class Event(base):
    __tablename__ = "events"
    __table_args__ = (
        CheckConstraint("fee_type = 'FREE' OR fee_amount IS NOT NULL", name="ck_events_paid_fee"),
        CheckConstraint("fee_amount IS NULL OR fee_amount >= 0", name="ck_events_fee_nonnegative"),
        CheckConstraint("capacity IS NULL OR capacity > 0", name="ck_events_capacity_positive"),
    )
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    domain_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("domains.id"), nullable=True)
    guild_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("guilds.id"), nullable=True)
    event_organizer_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    event_category_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("event_categories.id"), nullable=False)
    event_format_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("event_formats.id"), nullable=True)
    event_title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    eligibility: Mapped[str] = mapped_column(String(25), nullable=False, server_default=text("'ALL'"))
    fee_type: Mapped[str] = mapped_column(String(25), nullable=False, server_default=text("'FREE'"))
    fee_amount: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    has_prizes: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("FALSE"))
    has_benefits: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("FALSE"))
    is_sponsored: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("FALSE"))
    starts_at: Mapped[object | None] = mapped_column(DateTime(timezone=False), nullable=True)
    ends_at: Mapped[object | None] = mapped_column(DateTime(timezone=False), nullable=True)
    event_date: Mapped[object] = mapped_column(Date, nullable=False)
    event_time: Mapped[object] = mapped_column(Time, nullable=False)
    registration_deadline: Mapped[object | None] = mapped_column(DateTime(timezone=False), nullable=True)
    venue: Mapped[str | None] = mapped_column(Text, nullable=True)
    event_link_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    capacity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    event_status: Mapped[str] = mapped_column(String(20), nullable=False, server_default=text("'DRAFT'"))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("TRUE"))
