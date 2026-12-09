"""Profile models mapped exclusively to users and related tables in the supplied ER."""

from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import UserDefinedType

from database import base

JSON_VALUE = JSON().with_variant(JSONB(), "postgresql")
STRING_ARRAY = JSON().with_variant(ARRAY(Text()), "postgresql")


class ExistingEnum(UserDefinedType):
    """Let PostgreSQL infer an existing enum's type from its column.

    The ER defines enum values but no SQL type names. Avoid asyncpg's VARCHAR
    bind cast, which is incompatible with native enum columns of arbitrary names.
    This mapping never creates or replaces production enum types.
    """

    cache_ok = True
    render_bind_cast = False

    def get_col_spec(self, **kwargs):
        """Use VARCHAR only when creating the isolated test projections."""
        return "VARCHAR(25)"


ER_ENUM = String(25).with_variant(ExistingEnum(), "postgresql")


def database_now() -> datetime:
    """Use naive UTC to match the ER diagram's TIMESTAMP columns."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class AuditColumns:
    """Common audit fields from the ER diagram."""

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=database_now)
    created_by: Mapped[UUID | None] = mapped_column(Uuid)
    modified_at: Mapped[datetime | None] = mapped_column(DateTime)
    modified_by: Mapped[UUID | None] = mapped_column(Uuid)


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


class FounderPassport(AuditColumns, base):
    __tablename__ = "founder_passports"
    __table_args__ = (
        UniqueConstraint("user_id", "application_number"),
        CheckConstraint("application_number > 0"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    admin_id: Mapped[UUID | None] = mapped_column(Uuid)
    application_number: Mapped[int] = mapped_column(Integer, default=1)
    application_details: Mapped[dict] = mapped_column(JSON_VALUE, default=dict)
    document_urls: Mapped[list | None] = mapped_column(STRING_ARRAY)
    application_status: Mapped[str] = mapped_column(ER_ENUM, default="DRAFT")
    review_feedback: Mapped[str | None] = mapped_column(Text)
    interview_at: Mapped[datetime | None] = mapped_column(DateTime)
    interview_held_at: Mapped[datetime | None] = mapped_column(DateTime)
    interview_status: Mapped[str | None] = mapped_column(String(25))
    issued_at: Mapped[datetime | None] = mapped_column(DateTime)
    is_issued: Mapped[bool] = mapped_column(Boolean, default=False)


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


class MissionSubmission(base):
    """Read-only projection used solely for the completed-missions count."""

    __tablename__ = "mission_submissions"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    user_id: Mapped[UUID] = mapped_column(Uuid)
    ai_assessment_status: Mapped[str | None] = mapped_column(ER_ENUM)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
