"""Register only the ER projections used by this application."""

from src.models import leaderboard_model, passport_model, profile_model, roadmap_model

__all__ = ["leaderboard_model", "passport_model", "profile_model", "roadmap_model"]
