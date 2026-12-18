import uuid
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    Time,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import base


class Guild(base):
    __tablename__ = "guilds"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)


class User(base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class EventCategory(base):
    __tablename__ = "event_categories"
    __table_args__ = (
        CheckConstraint(
            "display_order > 0",
            name="event_categories_display_order_check",
        ),
        UniqueConstraint(
            "category_name",
            name="event_categories_category_name_key",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    name: Mapped[str] = mapped_column(
        "category_name",
        String(100),
        nullable=False,
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    display_order: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=text("true"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False),
        server_default=func.now(),
        nullable=False,
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )
    modified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=False),
        nullable=True,
    )
    modified_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )


class EventFormat(base):
    __tablename__ = "event_formats"
    __table_args__ = (
        CheckConstraint(
            "display_order > 0",
            name="event_formats_display_order_check",
        ),
        UniqueConstraint(
            "format_name",
            name="event_formats_format_name_key",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    name: Mapped[str] = mapped_column(
        "format_name",
        String(100),
        nullable=False,
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    display_order: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=text("true"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False),
        server_default=func.now(),
        nullable=False,
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )
    modified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=False),
        nullable=True,
    )
    modified_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )


class Event(base):
    __tablename__ = "events"
    __table_args__ = (
        CheckConstraint(
            "fee_amount IS NULL OR fee_amount >= 0",
            name="events_fee_amount_check",
        ),
        CheckConstraint(
            "fee_type = 'FREE' OR fee_amount IS NOT NULL",
            name="events_paid_fee_required_check",
        ),
        CheckConstraint(
            "capacity IS NULL OR capacity > 0",
            name="events_capacity_check",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    domain_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("domains.id", name="fk_events_domain"),
        nullable=True,
    )
    guild_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(Guild.__table__.c.id, name="fk_events_guild"),
        nullable=True,
    )
    event_organizer_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(
            "event_organizers.id",
            use_alter=True,
            name="fk_events_main_organizer",
        ),
        nullable=True,
    )
    event_title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    event_category_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(
            "event_categories.id",
            name="events_event_category_id_fkey",
        ),
        nullable=True,
    )
    event_format_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(
            "event_formats.id",
            name="events_event_format_id_fkey",
        ),
        nullable=True,
    )
    eligibility: Mapped[str] = mapped_column(
        Enum(
            "ALL",
            "FOUNDER",
            "MENTOR",
            "INVESTOR",
            name="event_eligibility_enum",
        ),
        default="ALL",
        server_default=text("'ALL'::event_eligibility_enum"),
        nullable=False,
    )
    fee_type: Mapped[str] = mapped_column(
        Enum("FREE", "PAID", name="event_fee_type_enum"),
        default="FREE",
        server_default=text("'FREE'::event_fee_type_enum"),
        nullable=False,
    )
    fee_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2),
        nullable=True,
    )
    has_prizes: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=text("false"),
        nullable=False,
    )
    has_benefits: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=text("false"),
        nullable=False,
    )
    is_sponsored: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=text("false"),
        nullable=False,
    )
    starts_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=False),
        nullable=True,
    )
    ends_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=False),
        nullable=True,
    )
    event_date: Mapped[date] = mapped_column(Date, nullable=False)
    event_time: Mapped[time] = mapped_column(Time, nullable=False)
    registration_deadline: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=False),
        nullable=True,
    )
    venue: Mapped[str | None] = mapped_column(Text, nullable=True)
    event_link_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    capacity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    event_status: Mapped[str] = mapped_column(
        String(20),
        default="DRAFT",
        server_default=text("'DRAFT'"),
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=text("true"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False),
        nullable=False,
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )
    modified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=False),
        nullable=True,
    )
    modified_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    category: Mapped[EventCategory | None] = relationship(
        "EventCategory",
        foreign_keys=[event_category_id],
        lazy="raise_on_sql",
    )
    event_format: Mapped[EventFormat | None] = relationship(
        "EventFormat",
        foreign_keys=[event_format_id],
        lazy="raise_on_sql",
    )

    @property
    def event_category(self) -> str | None:
        """Compatibility name for API rendering; the source of truth is event_category_id."""
        return self.category.name if self.category is not None else None


class EventOrganizer(base):
    __tablename__ = "event_organizers"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    event_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("events.id", name="fk_event_organizers_event"),
        nullable=False,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", name="fk_event_organizers_user"),
        nullable=False,
    )
    speaker_names: Mapped[list[str] | None] = mapped_column(
        ARRAY(String()),
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=text("true"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False),
        nullable=False,
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )
    modified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=False),
        nullable=True,
    )
    modified_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )


class EventRegistration(base):
    __tablename__ = "event_registrations"
    __table_args__ = (
        UniqueConstraint(
            "event_id",
            "user_id",
            name="uq_event_registrations",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    guild_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(
            Guild.__table__.c.id,
            name="fk_event_registrations_guild",
        ),
        nullable=True,
    )
    event_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("events.id", name="fk_event_registrations_event"),
        nullable=False,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", name="fk_event_registrations_user"),
        nullable=False,
    )
    is_participated: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=text("false"),
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=text("true"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False),
        nullable=False,
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )
    modified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=False),
        nullable=True,
    )
    modified_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )


class SavedEvent(base):
    __tablename__ = "saved_events"
    __table_args__ = (
        UniqueConstraint(
            "event_id",
            "user_id",
            name="saved_events_event_id_user_id_key",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    event_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("events.id", name="saved_events_event_id_fkey"),
        nullable=False,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", name="saved_events_user_id_fkey"),
        nullable=False,
    )
    is_saved: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=text("false"),
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=text("true"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False),
        server_default=func.now(),
        nullable=False,
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )
    modified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=False),
        nullable=True,
    )
    modified_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )


def openapi_request_body(model: type[BaseModel]) -> dict[str, Any]:
    schema = model.model_json_schema(mode="validation")
    definitions = schema.pop("$defs", {})

    def inline_references(value: Any) -> Any:
        if isinstance(value, dict):
            reference = value.get("$ref")
            if isinstance(reference, str) and reference.startswith("#/$defs/"):
                name = reference.rsplit("/", 1)[-1]
                resolved = inline_references(definitions[name])
                siblings = {
                    key: inline_references(item)
                    for key, item in value.items()
                    if key != "$ref"
                }
                return {**resolved, **siblings}
            return {
                key: inline_references(item)
                for key, item in value.items()
            }
        if isinstance(value, list):
            return [inline_references(item) for item in value]
        return value

    return {
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {
                    "schema": inline_references(schema),
                }
            },
        }
    }


class EventsErrorEnvelope(BaseModel):
    status: int
    message: str
    error: dict
    request_id: uuid.UUID
    timestamp: datetime


class EventsRegistrationRequest(BaseModel):
    event_uuid: uuid.UUID

    model_config = ConfigDict(extra="forbid")


class EventsRegistrationData(BaseModel):
    event_uuid: uuid.UUID


class EventsSavedRequest(BaseModel):
    event_uuid: uuid.UUID
    is_saved: bool

    model_config = ConfigDict(extra="forbid")


class EventsSavedData(BaseModel):
    event_uuid: uuid.UUID
    is_saved: bool
    saved_at: datetime | None = None


class EventsEventFilters(BaseModel):
    category: str | None = None
    format: str | None = None
    sort_by: Literal["soonest_first"] = "soonest_first"
    location: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    eligibility: str | None = None
    fee: str | None = None
    prizes_and_benefits: str | None = None
    sponsorship: str | None = None

    model_config = ConfigDict(extra="forbid")


class EventsEventListPaginationRequest(BaseModel):
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=10, ge=1, le=100)

    model_config = ConfigDict(extra="forbid")


class EventsEventListRequest(BaseModel):
    scope: Literal[
        "UPCOMING",
        "ONGOING",
        "MY_EVENTS",
        "SAVED",
        "PAST_HISTORY",
        "COMPLETED_EVENTS",
    ]
    search: str = Field(max_length=200)
    filters: EventsEventFilters
    pagination: EventsEventListPaginationRequest

    model_config = ConfigDict(extra="forbid")
