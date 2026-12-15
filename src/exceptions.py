class DashboardError(Exception):
    """Base exception for Dashboard-specific application failures."""


class DashboardRepositoryError(DashboardError):
    """Raised when Dashboard database operations fail."""


class DashboardForbiddenError(DashboardError):
    """Raised when the authenticated user is not allowed to access Dashboard."""


class DashboardConnectivityError(DashboardError):
    """Raised when the database endpoint cannot be reached."""
