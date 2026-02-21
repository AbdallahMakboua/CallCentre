"""Custom exceptions for AI module."""


class AIServiceError(Exception):
    """Base exception for AI service errors."""
    pass


class EscalationError(Exception):
    """Exception for escalation-related errors."""
    pass


class IntentClassificationError(Exception):
    """Exception for intent classification errors."""
    pass


class ConversationNotFoundError(Exception):
    """Exception for when conversation is not found."""
    pass


class InvalidMessageRoleError(Exception):
    """Exception for invalid message roles."""
    pass


class ClaudeAPIError(Exception):
    """Exception for Claude API errors."""
    pass


class VectorSearchError(Exception):
    """Exception for vector search errors."""
    pass
