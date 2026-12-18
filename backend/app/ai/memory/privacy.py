"""Privacy, consent, and sensitive-data filtering for conversation memory."""

from __future__ import annotations

import re

from app.ai.memory.models import MemoryType
from app.ai.rag.grounding import contains_prompt_injection

_SENSITIVE_PATTERNS = (
    re.compile(r"\b(?:\d[ -]*?){13,19}\b"),  # Payment card numbers
    re.compile(r"\b(?:password|passwd|secret_key|access_token|refresh_token)\s*[:=]", re.I),
    re.compile(r"\b(?:sk|pk|gsk|Bearer)[_-][A-Za-z0-9\-_]{10,}\b"),
    re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),  # SSN
    re.compile(r"\bcvv\s*[:=]?\s*\d{3,4}\b", re.I),
)


def contains_sensitive_data(text: str) -> bool:
    """Detect credentials, payment card numbers, tokens, or PII secrets."""
    return any(pattern.search(text) for pattern in _SENSITIVE_PATTERNS)


def is_safe_memory_content(text: str) -> bool:
    """Return True only if text has neither sensitive secrets nor prompt injection."""
    if not text or not text.strip():
        return False
    return not contains_sensitive_data(text) and not contains_prompt_injection(text)


def is_memory_permitted(
    *,
    memory_type: MemoryType,
    consent_granted: bool,
) -> bool:
    """Enforce explicit consent for long-term preference storage."""
    if memory_type == MemoryType.LONG_TERM:
        return consent_granted
    return True
