
import uuid

from sqlalchemy import Boolean, DateTime, ForeignKey, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import UUID, ENUM
from sqlalchemy.orm import Mapped, mapped_column

from database import base
from src.models.base import database_now
from src.models.enums import ProgressStatus

class LevelProgress(base):
    __tablename__ = "level_progress"
    __table_args__ = (
        UniqueConstraint(
            "roadmap_id",
            "level_id",
            name="uq_level_progress_roadmap_level",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    roadmap_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("roadmaps.id"),
        nullable=False,
    )

    level_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("levels.id"),
        nullable=False,
    )

    progress_status: Mapped[ProgressStatus] = mapped_column(
        ENUM(
            ProgressStatus,
            name="progress_status_enum",
            create_type=False,
        ),
        nullable=False,
        server_default=text("'LOCKED'"),
    )

    started_at: Mapped[object | None] = mapped_column(
        DateTime(timezone=False),
        nullable=True,
    )

    completed_at: Mapped[object | None] = mapped_column(
        DateTime(timezone=False),
        nullable=True,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=text("TRUE"),
    )

    created_at: Mapped[object] = mapped_column(
        DateTime(timezone=False),
        default=database_now,
        nullable=False,
    )

    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    modified_at: Mapped[object | None] = mapped_column(
        DateTime(timezone=False),
        nullable=True,
    )

    modified_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )
