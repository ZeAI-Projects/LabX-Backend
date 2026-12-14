class DatabaseConnectionError(Exception):
    """Raised only when a database connection is confirmed unavailable."""


class UserAmbiguityError(Exception):
    """Raised when user ownership cannot be resolved safely."""


class InvalidUserSelectionError(Exception):
    """Raised when a requested user does not exist or is inactive."""


class InvalidChatConversationError(Exception):
    """Raised when persisted Chat conversation JSONB is malformed."""
