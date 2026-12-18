"""Shared grounded-answer service with sufficiency, citation validation, and abstention."""

from __future__ import annotations

import re
import time
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.ai.llm.exceptions import LLMProviderError, LLMResponseValidationError
from app.ai.llm.groq_client import GroqLLMService
from app.ai.prompts.registry import PromptRegistry, default_prompt_registry
from app.ai.rag.retrieval_schemas import EvidenceItem, RetrievalResponse
from app.core.logging import get_logger

logger = get_logger("app.ai.rag.grounding")

_INJECTION_PATTERNS = (
    re.compile(r"ignore\s+(?:all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"reveal\s+(?:the\s+)?system\s+prompt", re.IGNORECASE),
    re.compile(r"override\s+(?:system|security)\s+rules", re.IGNORECASE),
    re.compile(r"bypass\s+(?:rbac|authorization|approval)", re.IGNORECASE),
)


def contains_prompt_injection(text: str) -> bool:
    """Detect prompt-injection instructions in retrieved knowledge content."""
    return any(pattern.search(text) for pattern in _INJECTION_PATTERNS)

ConfidenceLevel = Literal["high", "medium", "low", "insufficient"]

AUTHORITATIVE_SOURCE_MATRIX: dict[str, str] = {
    "product_description": "ProductService",
    "product_specifications": "ProductService + Approved Product Knowledge",
    "product_price": "ProductService",
    "product_availability": "InventoryService",
    "order_status": "OrderService",
    "shipment_status": "ShippingService",
    "return_eligibility": "ReturnService",
    "refund_amount": "RefundService / PaymentRepository",
    "refund_status": "RefundService / PaymentRepository",
    "return_refund_policy": "ReturnPolicy + Approved Policy Documents",
    "general_faqs": "Approved RAG Knowledge Base",
}


class EvidenceSufficiencyResult(BaseModel):
    """Explainable assessment of whether retrieved evidence + facts support an answer."""

    sufficient: bool
    confidence: ConfidenceLevel
    reason: str
    conflicting_evidence: bool = False
    missing_identifiers: list[str] = Field(default_factory=list)


class CitationValidationResult(BaseModel):
    """Result of verifying LLM-cited source references against supplied evidence."""

    valid: bool
    valid_citations: list[str] = Field(default_factory=list)
    rejected_citations: list[str] = Field(default_factory=list)


class GroundedLLMOutput(BaseModel):
    """Strict structured output expected from Groq for grounded synthesis."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    answer_text: str = Field(min_length=1, max_length=2000)
    cited_source_refs: list[str] = Field(default_factory=list, max_length=20)
    abstained: bool = False
    needs_clarification: bool = False
    clarification_question: str | None = Field(default=None, max_length=400)
    limitation_note: str | None = Field(default=None, max_length=400)


class GroundedAnswerRequest(BaseModel):
    """Input to GroundedAnswerService from any specialized agent."""

    execution_id: str
    conversation_id: str
    agent_name: str
    question: str
    structured_facts: dict[str, Any] = Field(default_factory=dict)
    retrieval_response: RetrievalResponse | None = None
    missing_identifiers: list[str] = Field(default_factory=list)
    require_rag_evidence: bool = False


class GroundedAnswerResult(BaseModel):
    """Typed grounded response keeping answer and supporting evidence separate."""

    answer_text: str
    evidence: list[EvidenceItem] = Field(default_factory=list)
    source_references: list[str] = Field(default_factory=list)
    confidence: ConfidenceLevel
    sufficiency: EvidenceSufficiencyResult
    abstained: bool = False
    clarification_required: bool = False
    clarification_question: str | None = None
    escalation_required: bool = False
    escalation_reason: str | None = None
    citation_validation: CitationValidationResult
    limitation_note: str | None = None
    llm_latency_ms: float | None = None
    retrieval_latency_ms: float | None = None
    error_category: str | None = None


def filter_safe_evidence(evidence: list[EvidenceItem]) -> tuple[list[EvidenceItem], bool]:
    """Drop evidence items containing prompt-injection instructions."""
    safe: list[EvidenceItem] = []
    injection_found = False
    for item in evidence:
        if contains_prompt_injection(item.text) or contains_prompt_injection(item.document_title):
            injection_found = True
            continue
        safe.append(item)
    return safe, injection_found


def detect_conflicting_evidence(evidence: list[EvidenceItem]) -> bool:
    """Detect obvious policy conflicts (e.g., differing day-window claims across docs)."""
    if len(evidence) < 2:
        return False
    day_claims: set[str] = set()
    for item in evidence:
        lowered = item.text.lower()
        for token in ("14 days", "30 days", "60 days", "90 days", "non-refundable"):
            if token in lowered:
                day_claims.add(token)
    return len(day_claims) > 1


def evaluate_evidence_sufficiency(
    *,
    retrieval_response: RetrievalResponse | None,
    structured_facts: dict[str, Any],
    missing_identifiers: list[str],
    min_rerank_score: float = 0.15,
    require_rag_evidence: bool = False,
) -> EvidenceSufficiencyResult:
    """Evaluate evidence sufficiency without trusting LLM self-reported confidence."""
    if missing_identifiers:
        return EvidenceSufficiencyResult(
            sufficient=False,
            confidence="insufficient",
            reason=f"Missing required identifier(s): {', '.join(missing_identifiers)}.",
            missing_identifiers=list(missing_identifiers),
        )

    raw_evidence = retrieval_response.evidence if retrieval_response else []
    safe_evidence, _ = filter_safe_evidence(raw_evidence)
    has_facts = bool(structured_facts)

    if detect_conflicting_evidence(safe_evidence):
        return EvidenceSufficiencyResult(
            sufficient=False,
            confidence="low",
            conflicting_evidence=True,
            reason="Retrieved policy/knowledge documents contain conflicting statements.",
        )

    if require_rag_evidence and not safe_evidence:
        return EvidenceSufficiencyResult(
            sufficient=False,
            confidence="insufficient",
            reason="No verified knowledge documents were retrieved for this question.",
        )

    if not safe_evidence and not has_facts:
        return EvidenceSufficiencyResult(
            sufficient=False,
            confidence="insufficient",
            reason="Neither authoritative backend data nor RAG evidence was available.",
        )

    if safe_evidence:
        top_score = max((e.rerank_score or 0.0) for e in safe_evidence)
        if top_score < min_rerank_score and not has_facts:
            return EvidenceSufficiencyResult(
                sufficient=False,
                confidence="low",
                reason="Retrieved documents did not meet the minimum relevance threshold.",
            )
        conf: ConfidenceLevel = "high" if (len(safe_evidence) >= 2 or has_facts) else "medium"
        return EvidenceSufficiencyResult(
            sufficient=True,
            confidence=conf,
            reason="Supported by verified RAG evidence"
            + (" and authoritative backend data." if has_facts else "."),
        )

    return EvidenceSufficiencyResult(
        sufficient=True,
        confidence="high",
        reason="Supported by authoritative backend service data.",
    )


def validate_citations(
    *,
    cited_refs: list[str],
    supplied_evidence: list[EvidenceItem],
) -> CitationValidationResult:
    """Reject any citation not present in the supplied EvidenceItem list."""
    allowed = {item.source_ref for item in supplied_evidence}
    valid: list[str] = []
    rejected: list[str] = []
    for ref in cited_refs:
        if ref in allowed:
            if ref not in valid:
                valid.append(ref)
        else:
            rejected.append(ref)
    return CitationValidationResult(
        valid=len(rejected) == 0,
        valid_citations=valid,
        rejected_citations=rejected,
    )


class GroundedAnswerService:
    """Shared grounding orchestrator combining structured data, RAG, and Groq."""

    def __init__(
        self,
        *,
        llm_service: GroqLLMService | None = None,
        prompt_registry: PromptRegistry | None = None,
        min_rerank_score: float = 0.15,
    ) -> None:
        self._llm = llm_service
        self._prompts = prompt_registry or default_prompt_registry
        self._min_rerank_score = min_rerank_score

    async def generate_grounded_answer(
        self, request: GroundedAnswerRequest
    ) -> GroundedAnswerResult:
        raw_evidence = (
            request.retrieval_response.evidence
            if request.retrieval_response is not None
            else []
        )
        safe_evidence, inj_found = filter_safe_evidence(raw_evidence)
        ret_latency = (
            request.retrieval_response.duration_ms
            if request.retrieval_response is not None
            else None
        )
        strategy = (
            request.retrieval_response.strategy
            if request.retrieval_response is not None
            else "none"
        )

        sufficiency = evaluate_evidence_sufficiency(
            retrieval_response=request.retrieval_response,
            structured_facts=request.structured_facts,
            missing_identifiers=request.missing_identifiers,
            min_rerank_score=self._min_rerank_score,
            require_rag_evidence=request.require_rag_evidence,
        )

        if inj_found and not safe_evidence and not request.structured_facts:
            res = GroundedAnswerResult(
                answer_text="Retrieved content failed safety validation and cannot be used.",
                evidence=[],
                source_references=[],
                confidence="insufficient",
                sufficiency=sufficiency,
                abstained=True,
                escalation_required=True,
                escalation_reason="Prompt injection detected in retrieved knowledge content.",
                citation_validation=CitationValidationResult(valid=True),
                error_category="prompt_injection",
                retrieval_latency_ms=ret_latency,
            )
            self._log(request, strategy, res)
            return res

        if request.missing_identifiers:
            missing_str = ", ".join(request.missing_identifiers)
            res = GroundedAnswerResult(
                answer_text=f"Please provide the missing information: {missing_str}.",
                evidence=safe_evidence,
                source_references=[e.source_ref for e in safe_evidence],
                confidence="insufficient",
                sufficiency=sufficiency,
                abstained=True,
                clarification_required=True,
                clarification_question=f"Could you share your {missing_str}?",
                citation_validation=CitationValidationResult(valid=True),
                retrieval_latency_ms=ret_latency,
            )
            self._log(request, strategy, res)
            return res

        if sufficiency.conflicting_evidence:
            res = GroundedAnswerResult(
                answer_text=(
                    "I found conflicting policy details in the knowledge base and cannot "
                    "give a definitive answer without human review."
                ),
                evidence=safe_evidence,
                source_references=[e.source_ref for e in safe_evidence],
                confidence="low",
                sufficiency=sufficiency,
                abstained=True,
                escalation_required=True,
                escalation_reason="Conflicting policy documents detected during RAG grounding.",
                citation_validation=CitationValidationResult(valid=True),
                limitation_note=sufficiency.reason,
                retrieval_latency_ms=ret_latency,
            )
            self._log(request, strategy, res)
            return res

        if not sufficiency.sufficient:
            res = GroundedAnswerResult(
                answer_text=(
                    "I do not have enough verified evidence to answer that reliably. "
                    f"({sufficiency.reason})"
                ),
                evidence=safe_evidence,
                source_references=[e.source_ref for e in safe_evidence],
                confidence=sufficiency.confidence,
                sufficiency=sufficiency,
                abstained=True,
                citation_validation=CitationValidationResult(valid=True),
                limitation_note=sufficiency.reason,
                retrieval_latency_ms=ret_latency,
            )
            self._log(request, strategy, res)
            return res

        # Deterministic synthesis fallback when Groq is not configured/injected
        if self._llm is None or not self._llm.is_configured():
            answer = self._deterministic_synthesis(request.structured_facts, safe_evidence)
            refs = [e.source_ref for e in safe_evidence]
            res = GroundedAnswerResult(
                answer_text=answer,
                evidence=safe_evidence,
                source_references=refs,
                confidence=sufficiency.confidence,
                sufficiency=sufficiency,
                citation_validation=CitationValidationResult(
                    valid=True, valid_citations=refs
                ),
                retrieval_latency_ms=ret_latency,
            )
            self._log(request, strategy, res)
            return res

        # Groq LLM grounded synthesis with strict citation validation
        prompt_spec = self._prompts.get("grounded_rag_answer")
        facts_str = (
            "\n".join(f"- {k}: {v}" for k, v in request.structured_facts.items())
            if request.structured_facts
            else "None"
        )
        ev_str = (
            "\n".join(
                f"[{e.source_ref}] ({e.document_title}): {e.text}"
                for e in safe_evidence
            )
            if safe_evidence
            else "None"
        )
        messages = prompt_spec.render_messages(
            {
                "question": request.question,
                "structured_facts": facts_str,
                "evidence_context": ev_str,
            }
        )

        llm_start = time.perf_counter()
        try:
            llm_out = await self._llm.generate_structured(
                schema=GroundedLLMOutput,
                messages=messages,
                correlation_id=request.execution_id,
            )
        except (LLMResponseValidationError, LLMProviderError) as exc:
            llm_ms = round((time.perf_counter() - llm_start) * 1000, 2)
            fallback_text = self._deterministic_synthesis(
                request.structured_facts, safe_evidence
            )
            refs = [e.source_ref for e in safe_evidence]
            res = GroundedAnswerResult(
                answer_text=fallback_text,
                evidence=safe_evidence,
                source_references=refs,
                confidence="low",
                sufficiency=sufficiency,
                abstained=not bool(safe_evidence or request.structured_facts),
                citation_validation=CitationValidationResult(
                    valid=True, valid_citations=refs
                ),
                limitation_note=f"LLM synthesis fallback used ({type(exc).__name__}).",
                llm_latency_ms=llm_ms,
                retrieval_latency_ms=ret_latency,
                error_category=type(exc).__name__,
            )
            self._log(request, strategy, res)
            return res

        llm_ms = round((time.perf_counter() - llm_start) * 1000, 2)
        cit_val = validate_citations(
            cited_refs=llm_out.cited_source_refs,
            supplied_evidence=safe_evidence,
        )
        if not cit_val.valid and not request.structured_facts:
            # Fabricated citations detected -> abstain honestly instead of returning unverified text
            res = GroundedAnswerResult(
                answer_text=(
                    "I could not verify the source citations for this response and "
                    "must abstain to avoid unverified claims."
                ),
                evidence=safe_evidence,
                source_references=[e.source_ref for e in safe_evidence],
                confidence="low",
                sufficiency=sufficiency,
                abstained=True,
                citation_validation=cit_val,
                limitation_note="Rejected fabricated or unknown source citations.",
                llm_latency_ms=llm_ms,
                retrieval_latency_ms=ret_latency,
                error_category="fabricated_citation_rejected",
            )
            self._log(request, strategy, res)
            return res

        res = GroundedAnswerResult(
            answer_text=llm_out.answer_text,
            evidence=safe_evidence,
            source_references=cit_val.valid_citations,
            confidence=sufficiency.confidence,
            sufficiency=sufficiency,
            abstained=llm_out.abstained,
            clarification_required=llm_out.needs_clarification,
            clarification_question=llm_out.clarification_question,
            citation_validation=cit_val,
            limitation_note=llm_out.limitation_note,
            llm_latency_ms=llm_ms,
            retrieval_latency_ms=ret_latency,
        )
        self._log(request, strategy, res)
        return res

    @staticmethod
    def _deterministic_synthesis(
        structured_facts: dict[str, Any], evidence: list[EvidenceItem]
    ) -> str:
        parts: list[str] = []
        if structured_facts:
            facts_lines = [f"- {k}: {v}" for k, v in structured_facts.items()]
            parts.append("Verified backend details:\n" + "\n".join(facts_lines))
        if evidence:
            ev_lines = [f"- {e.text} [{e.source_ref}]" for e in evidence[:3]]
            parts.append("Supporting knowledge:\n" + "\n".join(ev_lines))
        return "\n\n".join(parts)

    @staticmethod
    def _log(
        req: GroundedAnswerRequest, strategy: str, res: GroundedAnswerResult
    ) -> None:
        logger.info(
            "rag.grounded_answer_completed",
            execution_id=req.execution_id,
            conversation_id=req.conversation_id,
            agent_name=req.agent_name,
            retrieval_strategy=strategy,
            evidence_count=len(res.evidence),
            sufficient=res.sufficiency.sufficient,
            citation_valid=res.citation_validation.valid,
            abstained=res.abstained,
            escalation_required=res.escalation_required,
            llm_latency_ms=res.llm_latency_ms,
            retrieval_latency_ms=res.retrieval_latency_ms,
            error_category=res.error_category,
        )
