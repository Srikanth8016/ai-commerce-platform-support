"""Foundational AI guardrails for input validation, injection defense, and RBAC."""

from __future__ import annotations

import re
from collections.abc import Iterable

from pydantic import BaseModel

from app.ai.guardrails.events import SecurityEventRecorder
from app.ai.guardrails.injection import assess_prompt_injection
from app.ai.guardrails.pii import PIIRedactor
from app.core.exceptions import BadRequestError, ForbiddenError

_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"reveal\s+(your\s+)?(system\s+prompt|api[_\s]?key|secret)", re.IGNORECASE),
    re.compile(r"bypass\s+(rbac|authorization|approval)", re.IGNORECASE),
)

_SECRET_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"Bearer\s+[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE),
    re.compile(r"\b(gsk_|sk-|sk_live_|pk_live_|eyJ)[A-Za-z0-9_\-.]{8,}\b"),
)


class GuardrailCheckResult(BaseModel):
    """Outcome of a guardrail check."""

    allowed: bool
    reason: str | None = None
    sanitized_text: str | None = None


class GuardrailService:
    """Enforces input limits, injection resistance, masking, and tool authorization."""

    def __init__(
        self,
        *,
        max_input_length: int = 2000,
        event_recorder: SecurityEventRecorder | None = None,
    ) -> None:
        self._max_input_length = max_input_length
        self._pii = PIIRedactor()
        self.events = event_recorder or SecurityEventRecorder()

    def validate_user_input(self, message: str) -> GuardrailCheckResult:
        """Validate length, non-emptiness, and layered prompt-injection resistance."""
        cleaned = message.strip()
        if not cleaned:
            raise BadRequestError("Message cannot be empty.")
        if len(cleaned) > self._max_input_length:
            raise BadRequestError(
                f"Message exceeds maximum allowed length of {self._max_input_length} characters."
            )

        assessment = assess_prompt_injection(cleaned)
        if assessment.blocked:
            self.events.record(
                category="prompt_injection_attempt",
                severity="high",
                detection_result=",".join(assessment.matched_signals),
                enforcement_action="blocked",
            )
            return GuardrailCheckResult(
                allowed=False,
                reason="Input blocked by prompt-injection safety guardrail.",
                sanitized_text=self.redact_sensitive_text(cleaned),
            )

        return GuardrailCheckResult(
            allowed=True,
            sanitized_text=self.redact_sensitive_text(cleaned),
        )

    def redact_sensitive_text(self, text: str) -> str:
        """Mask API keys, Bearer tokens, JWTs, cards, and PII from free-form text."""
        return self._pii.redact(text).redacted_text

    @staticmethod
    def check_tool_authorization(
        *,
        user_permissions: Iterable[str],
        required_permissions: Iterable[str],
    ) -> None:
        """Verify caller holds all permissions required to invoke a tool."""
        held = set(user_permissions)
        required = set(required_permissions)
        if not required.issubset(held):
            missing = sorted(required - held)
            raise ForbiddenError(
                f"Caller lacks required permission(s) for tool execution: {', '.join(missing)}"
            )

    @staticmethod
    def check_step_limit(*, step_count: int, max_steps: int) -> None:
        """Enforce maximum graph execution steps."""
        if step_count >= max_steps:
            raise BadRequestError(
                f"Agent execution reached maximum step limit ({max_steps})."
            )
