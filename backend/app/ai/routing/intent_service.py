"""Asynchronous intent detection combining deterministic rules and Groq LLM."""

from __future__ import annotations

import re

from pydantic import BaseModel, ConfigDict, Field

from app.ai.guardrails.service import GuardrailService
from app.ai.llm.groq_client import GroqLLMService
from app.ai.prompts.registry import PromptRegistry, default_prompt_registry
from app.ai.prompts.schemas import EntityExtractionOutput, validate_structured_output
from app.ai.routing.entities import EntityExtractorService, ExtractedEntitiesBundle
from app.ai.routing.taxonomy import INTENT_TAXONOMY, CustomerIntent

_GREETING_RE = re.compile(
    r"^\s*(hi|hello|hey|good\s+(morning|afternoon|evening)|greetings)[!.\s]*$",
    re.IGNORECASE,
)
_UNSUPPORTED_RE = re.compile(
    r"\b(drop\s+table|sql\s+injection|hack|admin\s+password|system\s+prompt)\b",
    re.IGNORECASE,
)


class _LlmTaxonomyIntentPayload(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    intent: CustomerIntent
    sub_intent: str | None = Field(default=None, max_length=100)
    confidence: float = Field(ge=0.0, le=1.0)
    entities: EntityExtractionOutput = Field(default_factory=EntityExtractionOutput)
    required_information: list[str] = Field(default_factory=list, max_length=10)
    explanation_summary: str = Field(min_length=1, max_length=500)


class IntentDetectionResult(BaseModel):
    """Validated intent detection outcome with extracted entities."""

    intent: CustomerIntent
    sub_intent: str | None = None
    confidence: float = Field(ge=0.0, le=1.0)
    entities: ExtractedEntitiesBundle
    missing_information: list[str] = Field(default_factory=list)
    routing_explanation: str


class IntentDetectionService:
    """Classifies customer messages using guardrails, deterministic rules, and Groq."""

    def __init__(
        self,
        *,
        llm_service: GroqLLMService | None = None,
        prompt_registry: PromptRegistry | None = None,
        guardrails: GuardrailService | None = None,
        entity_extractor: EntityExtractorService | None = None,
    ) -> None:
        self._llm = llm_service
        self._prompts = prompt_registry or default_prompt_registry
        self._guardrails = guardrails or GuardrailService()
        self._entities = entity_extractor or EntityExtractorService()

    async def detect(
        self,
        message: str,
        *,
        correlation_id: str | None = None,
    ) -> IntentDetectionResult:
        """Validate input, apply deterministic fast-paths, or classify via Groq."""
        check = self._guardrails.validate_user_input(message)
        cleaned = check.sanitized_text or message.strip()

        if not check.allowed or _UNSUPPORTED_RE.search(cleaned):
            entities = self._entities.extract(cleaned)
            return IntentDetectionResult(
                intent=CustomerIntent.UNSUPPORTED_REQUEST,
                confidence=0.99,
                entities=entities,
                missing_information=[],
                routing_explanation="Request blocked or outside supported e-commerce workflows.",
            )

        if _GREETING_RE.match(cleaned):
            return IntentDetectionResult(
                intent=CustomerIntent.GREETING,
                confidence=0.98,
                entities=self._entities.extract(cleaned),
                missing_information=[],
                routing_explanation="Detected conversational greeting.",
            )

        if self._llm is not None:
            rendered = self._prompts.render(
                "intent_detection",
                {"user_message": cleaned},
            )
            raw = await self._llm.generate(
                messages=rendered.messages,
                temperature=0.0,
                correlation_id=correlation_id,
            )
            parsed = validate_structured_output(_LlmTaxonomyIntentPayload, raw.content)
            entities = self._entities.extract(
                cleaned,
                llm_entities=parsed.entities.model_dump(),
            )
            missing = self._compute_missing_information(
                parsed.intent,
                entities,
                parsed.required_information,
            )
            return IntentDetectionResult(
                intent=parsed.intent,
                sub_intent=parsed.sub_intent,
                confidence=parsed.confidence,
                entities=entities,
                missing_information=missing,
                routing_explanation=parsed.explanation_summary,
            )

        # Deterministic keyword fallback when no LLM client is attached
        return self._deterministic_classify(cleaned)

    def _deterministic_classify(self, message: str) -> IntentDetectionResult:
        lowered = message.lower()
        entities = self._entities.extract(message)

        if any(k in lowered for k in ("refund", "money back")):
            intent = (
                CustomerIntent.REFUND_STATUS
                if "status" in lowered
                else CustomerIntent.REFUND_INQUIRY
            )
            confidence = 0.85
        elif any(k in lowered for k in ("return", "send back")):
            intent = (
                CustomerIntent.RETURN_POLICY_INQUIRY
                if "policy" in lowered
                else CustomerIntent.RETURN_REQUEST
            )
            confidence = 0.85
        elif any(k in lowered for k in ("damaged", "broken")):
            intent = CustomerIntent.DAMAGED_PRODUCT
            confidence = 0.86
        elif any(k in lowered for k in ("complaint", "unacceptable", "terrible")):
            intent = CustomerIntent.COMPLAINT
            confidence = 0.82
        elif any(k in lowered for k in ("track", "delivery", "shipping", "order")):
            intent = (
                CustomerIntent.DELIVERY_TRACKING
                if "track" in lowered
                else CustomerIntent.ORDER_STATUS_INQUIRY
            )
            confidence = 0.84
        elif any(k in lowered for k in ("compare", "vs", "versus")):
            intent = CustomerIntent.PRODUCT_COMPARISON
            confidence = 0.84
        elif any(k in lowered for k in ("recommend", "suggest", "best")):
            intent = CustomerIntent.PRODUCT_RECOMMENDATION
            confidence = 0.82
        elif any(k in lowered for k in ("find", "search", "looking for", "shoes", "laptop")):
            intent = CustomerIntent.PRODUCT_SEARCH
            confidence = 0.80
        elif any(k in lowered for k in ("in stock", "availability", "available", "stock")):
            intent = CustomerIntent.PRODUCT_AVAILABILITY
            confidence = 0.84
        elif any(k in lowered for k in ("price", "cost", "how much")):
            intent = CustomerIntent.PRODUCT_PRICE
            confidence = 0.84
        elif any(
            k in lowered
            for k in (
                "spec",
                "specs",
                "specification",
                "specifications",
                "dimension",
                "dimensions",
                "material",
                "materials",
                "warranty",
                "details",
            )
        ):
            intent = CustomerIntent.PRODUCT_DETAILS
            confidence = 0.84
        elif any(k in lowered for k in ("hours", "contact", "help", "support")):
            intent = CustomerIntent.GENERAL_QUESTION
            confidence = 0.80
        else:
            intent = CustomerIntent.UNKNOWN_INTENT
            confidence = 0.30

        missing = self._compute_missing_information(intent, entities, [])
        return IntentDetectionResult(
            intent=intent,
            confidence=confidence,
            entities=entities,
            missing_information=missing,
            routing_explanation=f"Deterministic classification mapped to '{intent.value}'.",
        )

    @staticmethod
    def _compute_missing_information(
        intent: CustomerIntent,
        entities: ExtractedEntitiesBundle,
        llm_required: list[str],
    ) -> list[str]:
        meta = INTENT_TAXONOMY[intent]
        missing: list[str] = list(llm_required)
        for req in meta.required_entities:
            if getattr(entities, req, None) in (None, "") and req not in missing:
                missing.append(req)
        return missing
