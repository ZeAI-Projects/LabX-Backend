"""Compatibility exports for canonical auth and user models."""

from src.models.admin_model import Admin, AdminRole
from src.models.user_model import User, UserRole


__all__ = ["Admin", "AdminRole", "User", "UserRole"]
