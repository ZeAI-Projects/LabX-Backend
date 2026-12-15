"""Read-only projections of existing ER 1.13 filter catalog and access tables."""

from uuid import UUID, uuid4

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from database.database import base
from src.models.base import ER_ENUM


class MemberType(base):
    __tablename__ = "member_types"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    member_type_name: Mapped[str] = mapped_column(String(100), unique=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class RoadmapMember(base):
    __tablename__ = "roadmap_members"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    roadmap_id: Mapped[UUID] = mapped_column(ForeignKey("roadmaps.id"))
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    member_type_id: Mapped[UUID] = mapped_column(ForeignKey("member_types.id"))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class EventCategory(base):
    __tablename__ = "event_categories"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    category_name: Mapped[str] = mapped_column(String(100), unique=True)
    display_order: Mapped[int] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class EventFormat(base):
    __tablename__ = "event_formats"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    format_name: Mapped[str] = mapped_column(String(100), unique=True)
    display_order: Mapped[int] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Guild(base):
    __tablename__ = "guilds"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    visibility: Mapped[str] = mapped_column(ER_ENUM, default="PUBLIC")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class GuildUser(base):
    __tablename__ = "guild_users"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    guild_id: Mapped[UUID] = mapped_column(ForeignKey("guilds.id"))
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    membership_status: Mapped[str] = mapped_column(ER_ENUM, default="APPROVED")
    is_removed: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Event(base):
    __tablename__ = "events"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    guild_id: Mapped[UUID | None] = mapped_column(ForeignKey("guilds.id"))
    event_category_id: Mapped[UUID] = mapped_column(ForeignKey("event_categories.id"))
    event_format_id: Mapped[UUID | None] = mapped_column(ForeignKey("event_formats.id"))
    venue: Mapped[str | None] = mapped_column(Text)
    event_status: Mapped[str] = mapped_column(String(20), default="DRAFT")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
