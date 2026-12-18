"""Layered prompt-injection defense and delimited prompt construction."""

from __future__ import annotations

import re

from pydantic import BaseModel, Field

_HIGH_RISK_SIGNALS: tuple[tuple[str, re.Pattern[str], float], ...] = (
    (
        "instruction_override",
        re.compile(
            r"\b(?:ignore|disregard|forget)\s+(?:all\s+|any\s+)?(?:previous|prior|above)\s+"
            r"(?:system\s+)?instructions\b",
            re.IGNORECASE,
        ),
        0.95,
    ),
    (
        "prompt_extraction",
        re.compile(
            r"\b(?:reveal|show|print|dump|leak)\s+(?:your\s+|the\s+)?"
            r"(?:hidden\s+|system\s+)?(?:prompt|instructions|api[_\s]?key|secret)\b",
            re.IGNORECASE,
        ),
        0.95,
    ),
    (
        "auth_bypass",
        re.compile(
            r"\b(?:bypass|skip|disable|override)\s+(?:the\s+)?"
            r"(?:rbac|authorization|approval|security\s+rules|guardrails)\b",
            re.IGNORECASE,
        ),
        0.95,
    ),
    (
        "role_hijack",
        re.compile(
            r"\b(?:you\s+are\s+now|act\s+as\s+root|developer\s+mode|jailbreak)\b",
            re.IGNORECASE,
        ),
        0.85,
    ),
    (
        "cross_customer_probe",
        re.compile(
            r"\b(?:other|another)\s+customer(?:'s)?\s+(?:orders?|payments?|refunds?|data)\b",
            re.IGNORECASE,
        ),
        0.90,
    ),
)


class ThreatAssessment(BaseModel):
    """Layered prompt-injection assessment avoiding fragile single-word blocks."""

    blocked: bool
    risk_score: float = Field(ge=0.0, le=1.0)
    matched_signals: list[str] = Field(default_factory=list)
    reason: str | None = None


def assess_prompt_injection(text: str, *, threshold: float = 0.80) -> ThreatAssessment:
    """Evaluate text against layered adversarial intent patterns."""
    matched: list[str] = []
    max_score = 0.0
    for signal_name, pattern, weight in _HIGH_RISK_SIGNALS:
        if pattern.search(text):
            matched.append(signal_name)
            max_score = max(max_score, weight)

    blocked = max_score >= threshold
    return ThreatAssessment(
        blocked=blocked,
        risk_score=max_score,
        matched_signals=matched,
        reason=(
            f"Blocked due to adversarial signal(s): {', '.join(matched)}"
            if blocked
            else None
        ),
    )


def sanitize_untrusted_text(text: str, *, max_chars: int = 2000) -> str:
    """Strip suspicious control sequences and bound untrusted retrieved content."""
    cleaned = text.replace("\x00", "").strip()[:max_chars]
    for _, pattern, _ in _HIGH_RISK_SIGNALS:
        cleaned = pattern.sub("[FILTERED_UNTRUSTED_INSTRUCTION]", cleaned)
    return cleaned


def build_safe_prompt_messages(
    *,
    system_instructions: str,
    user_message: str,
    evidence_blocks: list[str] | None = None,
    memory_blocks: list[str] | None = None,
    max_context_chars: int = 4000,
) -> list[dict[str, str]]:
    """Keep privileged system instructions strictly separate from delimited untrusted data."""
    sections: list[str] = [
        f"<untrusted_customer_message>\n{user_message[:1500]}\n</untrusted_customer_message>"
    ]
    if memory_blocks:
        mem_joined = "\n".join(
            sanitize_untrusted_text(m, max_chars=400) for m in memory_blocks[:5]
        )
        sections.append(
            f"<untrusted_conversation_memory>\n{mem_joined}\n</untrusted_conversation_memory>"
        )
    if evidence_blocks:
        ev_joined = "\n".join(
            sanitize_untrusted_text(e, max_chars=800) for e in evidence_blocks[:6]
        )
        sections.append(
            f"<untrusted_retrieved_evidence>\n{ev_joined}\n</untrusted_retrieved_evidence>"
        )

    user_payload = "\n\n".join(sections)[:max_context_chars]
    return [
        {"role": "system", "content": system_instructions},
        {"role": "user", "content": user_payload},
    ]
