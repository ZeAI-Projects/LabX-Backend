"""Shared ER column types and audit fields; never creates production tables."""

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import JSON, Boolean, DateTime, String, Text, Uuid
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import UserDefinedType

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
