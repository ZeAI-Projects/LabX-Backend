class DashboardError(Exception):
    """Base exception for Dashboard-specific application failures."""


class DashboardRepositoryError(DashboardError):
    """Raised when Dashboard database operations fail."""
