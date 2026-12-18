"""Sensitive-data redaction and normalized error classification for AI telemetry."""

from __future__ import annotations

import re
from typing import Any

_SENSITIVE_KEYS = frozenset(
    {
        "password",
        "passwd",
        "secret",
        "api_key",
        "apikey",
        "token",
        "access_token",
        "refresh_token",
        "authorization",
        "card_number",
        "cvv",
        "ssn",
        "prompt",
        "completion",
        "raw_message",
    }
)

_INLINE_SECRET_PATTERNS = (
    re.compile(r"\b(?:Bearer\s+[A-Za-z0-9\-_.]{8,}|(?:sk|pk|gsk|tok)[_-][A-Za-z0-9\-_]{8,})\b"),
    re.compile(r"\b(?:\d[ -]*?){13,19}\b"),
    re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
)


def redact_text(text: str) -> str:
    """Redact inline API keys, tokens, card numbers, and SSNs from telemetry strings."""
    cleaned = text
    for pattern in _INLINE_SECRET_PATTERNS:
        cleaned = pattern.sub("[REDACTED]", cleaned)
    return cleaned


def redact_attributes(attrs: dict[str, Any]) -> dict[str, Any]:
    """Return a shallow-redacted copy of span/log attributes."""
    safe: dict[str, Any] = {}
    for key, val in attrs.items():
        if key.lower() in _SENSITIVE_KEYS:
            safe[key] = "[REDACTED]"
        elif isinstance(val, str):
            safe[key] = redact_text(val)
        elif isinstance(val, dict):
            safe[key] = redact_attributes(val)
        else:
            safe[key] = val
    return safe


def classify_error(exc_or_name: Exception | str) -> str:
    """Map exceptions/categories to bounded telemetry error classes."""
    name = exc_or_name if isinstance(exc_or_name, str) else type(exc_or_name).__name__
    lowered = name.lower()
    if "ratelimit" in lowered or "429" in lowered:
        return "rate_limit"
    if "timeout" in lowered:
        return "timeout"
    if "validation" in lowered or "badrequest" in lowered:
        return "validation"
    if "forbidden" in lowered or "permission" in lowered or "unauthorized" in lowered:
        return "permission_denied"
    if "unavailable" in lowered or "connection" in lowered:
        return "dependency_unavailable"
    if "llm" in lowered or "provider" in lowered:
        return "provider_error"
    return "internal_error"
