"""Configurable PII and sensitive-data detection and redaction."""

from __future__ import annotations

import re

from pydantic import BaseModel, Field

_PII_RULES: tuple[tuple[str, re.Pattern[str], str], ...] = (
    (
        "auth_token",
        re.compile(
            r"\b(?:Bearer\s+[A-Za-z0-9\-_.~+/=]{8,}|(?:gsk_|sk-|sk_live_|pk_live_|eyJ)[A-Za-z0-9_\-.]{8,})\b",
            re.IGNORECASE,
        ),
        "[REDACTED]",
    ),
    (
        "password_secret",
        re.compile(
            r"\b(?:password|passwd|secret_key|api_key)\s*[:=]\s*\S+",
            re.IGNORECASE,
        ),
        "[REDACTED]",
    ),
    (
        "payment_card",
        re.compile(r"\b(?:\d[ -]*?){13,19}\b"),
        "[REDACTED_CARD]",
    ),
    (
        "ssn",
        re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
        "[REDACTED_SSN]",
    ),
    (
        "email",
        re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
        "[REDACTED_EMAIL]",
    ),
    (
        "phone",
        re.compile(r"(?<!\w)(?:\+?\d{1,3}[\s.-]?)?\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}\b"),
        "[REDACTED_PHONE]",
    ),
)


class PIIDetectionResult(BaseModel):
    """Result of regex-based sensitive-data scanning and redaction."""

    has_pii: bool
    categories_detected: list[str] = Field(default_factory=list)
    redacted_text: str
    redaction_count: int = 0


class PIIRedactor:
    """Detects and masks sensitive credentials and PII in logs and untrusted text.

    Limitation: Regex-based detection may produce false positives on long numeric
    sequences and cannot guarantee 100% recall on unstructured free-text PII.
    """

    def redact(self, text: str) -> PIIDetectionResult:
        masked = text
        categories: list[str] = []
        total_count = 0
        for label, pattern, replacement in _PII_RULES:
            masked, count = pattern.subn(replacement, masked)
            if count > 0:
                categories.append(label)
                total_count += count
        return PIIDetectionResult(
            has_pii=total_count > 0,
            categories_detected=categories,
            redacted_text=masked,
            redaction_count=total_count,
        )
