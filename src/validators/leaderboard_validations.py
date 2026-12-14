"""Pure validation for leaderboard query parameters."""

from uuid import UUID


def unique_domains(value: list[UUID] | None) -> list[UUID] | None:
    """Reject duplicate UUIDs even if their text representations differ."""
    if value and len(set(value)) != len(value):
        raise ValueError("Each domain must be unique.")
    return value


def clean_search(value: str | None) -> str | None:
    """Treat surrounding whitespace as empty and reject the null character."""
    if value and "\x00" in value:
        raise ValueError("Search cannot contain a null character.")
    return (value or "").strip() or None


def validate_level(value: object) -> object:
    """Accept integer query text without coercing decimal values or booleans."""
    if value is None or type(value) is int:
        return value
    if isinstance(value, str) and value.isascii() and value.isdecimal():
        return value
    raise ValueError("Level must be a positive integer.")
