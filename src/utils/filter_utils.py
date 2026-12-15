"""Stable dropdown choices from the unified contract and confirmed screenshots."""

from collections.abc import Iterable

from src.models.filter_schemas import FilterOption, FilterStatusOption

ROADMAP_STATUSES = (
    ("roadmap-status-pending", "Assessment Pending"),
    ("roadmap-status-ready", "Roadmap Ready"),
    ("roadmap-status-in-progress", "Roadmap Inprogress"),
    ("roadmap-status-completed", "Roadmap Completed"),
    ("roadmap-status-abandoned", "Abandoned"),
)
LEADERBOARD_STAGES = ("Discover", "Validate", "Build", "Launch", "Grow")
ACHIEVEMENT_CATEGORIES = ("Consistency", "Events", "General", "Missions", "Roadmap", "Social Interaction")
ACHIEVEMENT_SORTS = (
    ("highest_progress", "Highest progress"),
    ("name_asc", "Name A to Z"),
    ("recently_earned", "Recently earned"),
    ("name_desc", "Name Z to A"),
)
EVENT_SORTS = (("soonest_first", "Soonest first"), ("latest_first", "Latest first"))
LEGACY_EVENT_FORMATS = ("Online", "In person", "Hybrid")
COLLABORATION_AVAILABILITY = (
    ("unspecified", "Not specified"),
    ("open", "Open to collaboration"),
    ("selective", "Open to selected opportunities"),
    ("unavailable", "Not available currently"),
)
FUNDRAISING_STATUS = (
    ("undisclosed", "Prefer not to disclose"),
    ("not_raising", "Not raising"),
    ("preparing", "Preparing to raise"),
    ("raising", "Raising"),
)


def options(choices: Iterable[tuple[str, str]]) -> list[FilterOption]:
    """Build independent response models without sharing mutable state."""
    return [FilterOption(value=value, label=label) for value, label in choices]


def label_options(labels: Iterable[str]) -> list[FilterOption]:
    """Preserve contract values that use their display labels as query values."""
    return options((label, label) for label in labels)


def roadmap_statuses() -> list[FilterStatusOption]:
    """Publish all permitted lifecycle choices, not a claim about any roadmap."""
    return [FilterStatusOption(id=key, status=label) for key, label in ROADMAP_STATUSES]
