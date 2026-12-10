from src.utils.helper_utils import normalize_uuid


def normalize_founder_id(user_id: str | None) -> str | None:
    """Return a canonical Founder UUID, or None for a missing or invalid ID."""
    return normalize_uuid(user_id)
