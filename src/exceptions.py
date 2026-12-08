class DatabaseConnectionError(Exception):
    """Raised only when a database connection is confirmed unavailable."""


class FounderAmbiguityError(Exception):
    """Raised when Founder ownership cannot be resolved safely."""


class InvalidChatConversationError(Exception):
    """Raised when persisted Chat conversation JSONB is malformed."""
