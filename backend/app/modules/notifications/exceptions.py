"""Custom exceptions for notifications module."""


class NotificationError(Exception):
    """Base exception for notification-related errors."""
    pass


class TemplateError(NotificationError):
    """Exception raised when email template rendering fails."""
    pass


class EmailDeliveryError(NotificationError):
    """Exception raised when email delivery fails."""
    pass


class RateLimitError(NotificationError):
    """Exception raised when email rate limits are exceeded."""
    pass


class PreferenceError(NotificationError):
    """Exception raised when notification preference operations fail."""
    pass
