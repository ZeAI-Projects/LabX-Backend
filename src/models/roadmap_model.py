"""Existing roadmap tables projected for profile progress and project selection."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from database.database import base
from src.models.base import ER_ENUM, AuditColumns


class Domain(AuditColumns, base):
    __tablename__ = "domains"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    domain_name: Mapped[str] = mapped_column(String(120), unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    icon_url: Mapped[str | None] = mapped_column(String(500))
    display_order: Mapped[int] = mapped_column(Integer)


class Roadmap(AuditColumns, base):
    """Founder-owned roadmaps exposed as project summaries by this API."""

    __tablename__ = "roadmaps"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    domain_id: Mapped[UUID] = mapped_column(ForeignKey("domains.id"))
    roadmap_name: Mapped[str] = mapped_column(String(200))
    roadmap_description: Mapped[str | None] = mapped_column(Text)
    roadmap_type: Mapped[str] = mapped_column(String(20), default="BUSINESS")


class MissionSubmission(base):
    """Read-only projection for completed missions and leaderboard activity dates."""

    __tablename__ = "mission_submissions"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    roadmap_id: Mapped[UUID] = mapped_column(ForeignKey("roadmaps.id"))
    mission_id: Mapped[UUID] = mapped_column(Uuid)
    user_id: Mapped[UUID] = mapped_column(Uuid)
    ai_assessment_status: Mapped[str | None] = mapped_column(ER_ENUM)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime)
    ai_assessed_at: Mapped[datetime | None] = mapped_column(DateTime)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Stage(base):
    """Read-only progression projection."""

    __tablename__ = "stages"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    stage_name: Mapped[str] = mapped_column(String(100))
    stage_order: Mapped[int] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Level(base):
    __tablename__ = "levels"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    stage_id: Mapped[UUID] = mapped_column(ForeignKey("stages.id"))
    level_order: Mapped[int] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class LevelProgress(base):
    __tablename__ = "level_progress"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    roadmap_id: Mapped[UUID] = mapped_column(ForeignKey("roadmaps.id"))
    level_id: Mapped[UUID] = mapped_column(ForeignKey("levels.id"))
    progress_status: Mapped[str] = mapped_column(ER_ENUM, default="LOCKED")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class RoadmapDetail(base):
    __tablename__ = "roadmap_details"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    roadmap_id: Mapped[UUID] = mapped_column(ForeignKey("roadmaps.id"))
    mission_id: Mapped[UUID] = mapped_column(Uuid)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
