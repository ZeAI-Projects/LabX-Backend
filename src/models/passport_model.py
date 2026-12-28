
"""Founder Passport model mapping from ER 1.14."""

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from database import base
from src.models.base import ER_ENUM, JSON_VALUE, STRING_ARRAY, database_now


class FounderPassport(base):
    __tablename__ = "founder_passports"

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "application_number",
            name="uq_founder_passports_user_application",
        ),
        CheckConstraint(
            "application_number > 0",
            name="ck_founder_passports_application_number",
        ),
        Index(
            "uq_founder_passports_approved_active_user",
            "user_id",
            unique=True,
            postgresql_where=text(
                "application_status = 'APPROVED' AND is_active = TRUE"
            ),
        ),
    )

    # Primary Key
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    # User Relationship
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id"),
        nullable=False,
    )

    # Admin Relationship
    # The actual FK constraint is maintained in Supabase.
    admin_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Application Information
    application_number: Mapped[int] = mapped_column(
        SmallInteger,
        nullable=False,
        default=1,
        server_default=text("1"),
    )

    application_details: Mapped[dict] = mapped_column(
        JSON_VALUE,
        nullable=False,
        default=dict,
        server_default=text("'{}'"),
    )

    document_urls: Mapped[list[str] | None] = mapped_column(
        STRING_ARRAY,
        nullable=True,
    )

    # Application Status and Review
    application_status: Mapped[str] = mapped_column(
        ER_ENUM,
        nullable=False,
        default="DRAFT",
        server_default=text("'DRAFT'"),
    )

    review_feedback: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    # Interview Information
    interview_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=False),
        nullable=True,
    )

    interview_held_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=False),
        nullable=True,
    )

    interview_status: Mapped[str | None] = mapped_column(
        String(25),
        nullable=True,
    )

    # Passport Issuance
    issued_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=False),
        nullable=True,
    )

    is_issued: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("FALSE"),
    )

    # Audit Information
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("TRUE"),
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False),
        default=database_now,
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
