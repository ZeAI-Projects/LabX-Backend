"""Register only the ER projections used by this application."""

from src.models import passport_model, profile_model, roadmap_model

__all__ = ["passport_model", "profile_model", "roadmap_model"]
