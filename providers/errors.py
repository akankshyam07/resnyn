"""Normalized provider error types shared across all model providers."""

from enum import Enum


class ErrorCategory(str, Enum):
    AUTH = "auth"
    RATE_LIMIT = "rate_limit"
    TIMEOUT = "timeout"
    CONTEXT_LENGTH = "context_length"
    BAD_REQUEST = "bad_request"
    UNAVAILABLE = "unavailable"
    UNKNOWN = "unknown"


class ProviderError(Exception):
    """Normalized error raised by any model provider instead of SDK-specific exceptions."""

    def __init__(
        self,
        message: str,
        category: ErrorCategory,
        original: Exception | None = None,
    ) -> None:
        super().__init__(message)
        self.category = category
        self.original = original

    @property
    def is_transient(self) -> bool:
        """True if the error is likely recoverable on retry."""
        return self.category in (
            ErrorCategory.RATE_LIMIT,
            ErrorCategory.TIMEOUT,
            ErrorCategory.UNAVAILABLE,
        )
