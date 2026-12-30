
class DashboardForbiddenError(Exception):
    """Raised when a non-Founder attempts to access the Dashboard."""

    def __init__(
        self,
        message: str = "Dashboard access is restricted to Founders",
    ) -> None:
        self.message = message
        super().__init__(self.message)


class DashboardConnectivityError(Exception):
    """Raised when the Dashboard database is unreachable."""

    def __init__(
        self,
        message: str = "Dashboard database endpoint is unreachable",
    ) -> None:
        self.message = message
        super().__init__(self.message)


class DashboardRepositoryError(Exception):
    """Raised when a Dashboard database operation fails."""

    def __init__(
        self,
        message: str = "Dashboard repository operation failed",
    ) -> None:
        self.message = message
        super().__init__(self.message)


class DailyQuestError(Exception):
    """Base exception for Daily Quest operations."""

    def __init__(
        self,
        message: str = "Daily Quest operation failed",
    ) -> None:
        self.message = message
        super().__init__(self.message)


class DailyQuestNotFoundError(DailyQuestError):
    """Raised when the requested quest does not exist or is inactive."""

    def __init__(
        self,
        message: str = "Daily Quest not found or inactive",
    ) -> None:
        super().__init__(message)


class DailyQuestValidationError(DailyQuestError):
    """Raised when Daily Quest request validation fails."""

    def __init__(
        self,
        message: str = "Invalid Daily Quest request",
    ) -> None:
        super().__init__(message)


class DailyQuestRepositoryError(DailyQuestError):
    """Raised when a Daily Quest database operation fails."""

    def __init__(
        self,
        message: str = "Daily Quest database operation failed",
    ) -> None:
        super().__init__(message)

class AchievementsError(Exception):
    """Base exception for Achievements operations."""

    def __init__(
        self,
        message: str = "Achievements operation failed",
    ) -> None:
        self.message = message
        super().__init__(self.message)

class AchievementsRepositoryError(AchievementsError):
    """Raised when an Achievements database operation fails."""

    def __init__(
        self,
        message: str = "Achievements database operation failed",
    ) -> None:
        super().__init__(message)
class DatabaseConnectionError(Exception):
    """Raised only when a database connection is confirmed unavailable."""


class UserAmbiguityError(Exception):
    """Raised when user ownership cannot be resolved safely."""


class InvalidUserSelectionError(Exception):
    """Raised when a requested user does not exist or is inactive."""


class InvalidChatConversationError(Exception):
    """Raised when persisted Chat conversation JSONB is malformed."""
