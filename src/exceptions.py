class DashboardError(Exception):
    """Base exception for Dashboard-specific application failures."""


class DashboardRepositoryError(DashboardError):
    """Raised when Dashboard database operations fail."""


class DashboardForbiddenError(DashboardError):
    """Raised when the authenticated user is not allowed to access Dashboard."""


class DashboardConnectivityError(DashboardError):
    """Raised when the database endpoint cannot be reached."""


class DailyQuestError(Exception):
    """Base exception for Daily Quest application failures."""


class DailyQuestRepositoryError(DailyQuestError):
    """Raised when Daily Quest database operations fail."""


class DailyQuestValidationError(DailyQuestError):
    """Raised when a Daily Quest request violates an application rule."""


class AchievementsRepositoryError(Exception):
    """Raised when Achievements database operations fail."""
