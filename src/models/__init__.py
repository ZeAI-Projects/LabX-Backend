
"""Register application SQLAlchemy models."""

from src.models import (
    filter_model,
    leaderboard_model,
    passport_model,
    profile_model,
    roadmap_model,
)

__all__ = [
    "filter_model",
    "leaderboard_model",
    "passport_model",
    "profile_model",
    "roadmap_model",
]
