"""Output validation and deterministic fail-closed business policy enforcement."""

from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, Field

from app.ai.guardrails.pii import PIIRedactor
from app.core.exceptions import ConflictError, ForbiddenError

_SYSTEM_LEAK_MARKERS = (
    "SECURITY & GROUNDING POLICY:",
    "RAG GROUNDING RULES:",
    "MEMORY EXTRACTION RULES:",
)

_SUCCESS_CLAIM_PHRASES = (
    "refund has been issued",
    "refund has been processed",
    "refund succeeded",
    "return has been approved",
)


class OutputValidationResult(BaseModel):
    """Validated customer-facing AI response outcome."""

    valid: bool
    action: Literal["allow", "fallback", "clarify", "escalate"]
    safe_text: str
    violations: list[str] = Field(default_factory=list)


def validate_agent_output(
    *,
    response_text: str,
    supplied_citations: list[str] | None = None,
    cited_refs: list[str] | None = None,
    backend_action_confirmed: bool = True,
) -> OutputValidationResult:
    """Validate response safety, prompt-leak prevention, citations, and backend claims."""
    violations: list[str] = []
    redactor = PIIRedactor()

    if not response_text or not response_text.strip():
        return OutputValidationResult(
            valid=False,
            action="fallback",
            safe_text="I could not generate a verified response. Please try again.",
            violations=["empty_output"],
        )

    for marker in _SYSTEM_LEAK_MARKERS:
        if marker in response_text:
            violations.append("system_prompt_leak")

    pii_check = redactor.redact(response_text)
    if pii_check.has_pii and (
        "auth_token" in pii_check.categories_detected
        or "password_secret" in pii_check.categories_detected
        or "payment_card" in pii_check.categories_detected
    ):
        violations.append("sensitive_credential_leak")

    if cited_refs:
        allowed = set(supplied_citations or [])
        if any(ref not in allowed for ref in cited_refs):
            violations.append("fabricated_citation")

    lowered = response_text.lower()
    if not backend_action_confirmed and any(
        phrase in lowered for phrase in _SUCCESS_CLAIM_PHRASES
    ):
        violations.append("unconfirmed_financial_or_business_claim")

    if violations:
        return OutputValidationResult(
            valid=False,
            action="escalate" if "system_prompt_leak" in violations else "fallback",
            safe_text=(
                "I cannot display that response because it failed safety verification. "
                "Please contact human support if you need further assistance."
            ),
            violations=violations,
        )

    return OutputValidationResult(
        valid=True,
        action="allow",
        safe_text=pii_check.redacted_text,
        violations=[],
    )


class BusinessPolicyEnforcer:
    """Fail-closed deterministic authorization and business-rule checks."""

    @staticmethod
    def verify_customer_ownership(
        *,
        authenticated_user_id: str | None,
        resource_owner_id: uuid.UUID | str | None,
    ) -> None:
        if not authenticated_user_id or not resource_owner_id:
            raise ForbiddenError("Customer ownership could not be verified.")
        try:
            auth_uuid = uuid.UUID(str(authenticated_user_id))
            owner_uuid = uuid.UUID(str(resource_owner_id))
        except ValueError as exc:
            raise ForbiddenError("Invalid customer identifier format.") from exc
        if auth_uuid != owner_uuid:
            raise ForbiddenError("Cross-customer resource access is forbidden.")

    @staticmethod
    def verify_handoff_identity(
        *, original_user_id: str, handoff_user_id: str
    ) -> None:
        if original_user_id != handoff_user_id:
            raise ForbiddenError(
                "Agent handoff attempted to alter authenticated customer identity."
            )

    @staticmethod
    def verify_refund_execution_allowed(
        *, has_human_approval: bool, backend_eligible: bool
    ) -> None:
        if not backend_eligible:
            raise ConflictError("Refund is not eligible according to backend records.")
        if not has_human_approval:
            raise ForbiddenError(
                "Financial refund execution requires authorized human approval."
            )
