"""Typed LLM exceptions mapped safely into FastAPI error responses."""

from __future__ import annotations

from fastapi import status

from app.core.exceptions import (
    RateLimitExceededError,
    ServiceUnavailableError,
)


class LLMConfigurationError(ServiceUnavailableError):
    """Raised when Groq LLM configuration is missing or invalid."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    error_code = "llm_configuration_error"


class LLMAuthenticationError(ServiceUnavailableError):
    """Raised when Groq rejects backend API credentials (non-retryable)."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    error_code = "llm_authentication_error"


class LLMRateLimitError(RateLimitExceededError):
    """Raised when Groq rate limits are exceeded after bounded retries."""

    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    error_code = "llm_rate_limit"

    def __init__(
        self,
        message: str = "Groq LLM rate limit exceeded. Please try again shortly.",
        *,
        retry_after_seconds: float | None = None,
    ) -> None:
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds


class LLMTimeoutError(ServiceUnavailableError):
    """Raised when a Groq LLM request exceeds configured timeout."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    error_code = "llm_timeout"


class LLMProviderError(ServiceUnavailableError):
    """Raised when Groq returns an upstream server or connection failure."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    error_code = "llm_provider_error"


class LLMResponseValidationError(ServiceUnavailableError):
    """Raised when Groq returns malformed JSON or fails schema validation."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    error_code = "llm_response_validation_error"


class LLMStreamError(ServiceUnavailableError):
    """Raised when an active Groq streaming response is interrupted or fails."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    error_code = "llm_stream_error"
