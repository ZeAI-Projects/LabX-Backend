"""UTC interpretation for the ER's timestamp columns."""

from datetime import datetime, timezone


def as_utc(value: datetime | None) -> datetime | None:
    """Treat naive database timestamps as UTC."""
    if value is not None and value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value
