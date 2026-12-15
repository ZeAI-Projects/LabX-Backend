"""Account and achievement projections used by the Profile API."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from database.database import base
from src.models.base import ER_ENUM, JSON_VALUE, AuditColumns, database_now


class User(AuditColumns, base):
    __tablename__ = "users"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    admin_id: Mapped[UUID | None] = mapped_column(Uuid)
    name: Mapped[str] = mapped_column(String(200))
    username: Mapped[str] = mapped_column(String(100), unique=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    role: Mapped[str] = mapped_column(ER_ENUM, default="FOUNDER")
    avatar_url: Mapped[str | None] = mapped_column(String(500))
    verification_status: Mapped[str | None] = mapped_column(ER_ENUM)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime)
    has_founder_passport: Mapped[bool] = mapped_column(Boolean, default=False)
    labx_points: Mapped[int] = mapped_column(Integer, default=0)
    assessment_completed: Mapped[bool] = mapped_column(Boolean, default=False)


class Achievement(AuditColumns, base):
    __tablename__ = "achievements"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    achievement_name: Mapped[str] = mapped_column(String(150), unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    badge_icon_url: Mapped[str | None] = mapped_column(String(500))
    criteria: Mapped[dict] = mapped_column(JSON_VALUE, default=dict)
    reward_points: Mapped[int] = mapped_column(Integer, default=0)


class UserAchievement(AuditColumns, base):
    __tablename__ = "user_achievements"
    __table_args__ = (UniqueConstraint("user_id", "achievement_id"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    achievement_id: Mapped[UUID] = mapped_column(ForeignKey("achievements.id"))
    awarded_at: Mapped[datetime] = mapped_column(DateTime, default=database_now)
