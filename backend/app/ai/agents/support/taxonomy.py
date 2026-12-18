"""Centralized Support Issue Taxonomy and issue classification."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field

from app.ai.guardrails.service import GuardrailService
from app.ai.llm.groq_client import GroqLLMService
from app.ai.prompts.registry import PromptRegistry, default_prompt_registry
from app.ai.prompts.schemas import SupportResponseOutput, validate_structured_output


class SupportIssueCategory(StrEnum):
    """Supported customer support issue categories."""

    DAMAGED_PRODUCT = "damaged_product"
    MISSING_ITEM = "missing_item"
    INCORRECT_ITEM = "incorrect_item"
    PAYMENT_PROBLEM = "payment_problem"
    DELIVERY_PROBLEM = "delivery_problem"
    ACCOUNT_PROBLEM = "account_problem"
    PRODUCT_PROBLEM = "product_problem"
    WEBSITE_PROBLEM = "website_problem"
    REFUND_PROBLEM = "refund_problem"
    GENERAL_QUESTION = "general_question"
    OTHER = "other"


class IssueClassificationResult(BaseModel):
    """Structured issue understanding output (untrusted customer claims)."""

    category: SupportIssueCategory
    summary: str = Field(min_length=1, max_length=300)
    recommended_next_step: str = Field(min_length=1, max_length=300)
    escalation_recommended: bool = False


class SupportIssueClassifier:
    """Classifies support complaints using deterministic rules or Groq."""

    def __init__(
        self,
        *,
        llm_service: GroqLLMService | None = None,
        prompt_registry: PromptRegistry | None = None,
        guardrails: GuardrailService | None = None,
    ) -> None:
        self._llm = llm_service
        self._prompts = prompt_registry or default_prompt_registry
        self._guardrails = guardrails or GuardrailService()

    async def classify(
        self,
        message: str,
        *,
        correlation_id: str | None = None,
    ) -> IssueClassificationResult:
        check = self._guardrails.validate_user_input(message)
        cleaned = check.sanitized_text or message.strip()

        if self._llm is not None:
            rendered = self._prompts.render(
                "support_response",
                {"user_message": cleaned},
            )
            raw = await self._llm.generate(
                messages=rendered.messages,
                temperature=0.0,
                correlation_id=correlation_id,
            )
            parsed = validate_structured_output(SupportResponseOutput, raw.content)
            category = self._map_text_to_category(parsed.detected_issue)
            return IssueClassificationResult(
                category=category,
                summary=parsed.detected_issue[:300],
                recommended_next_step=parsed.recommended_next_step,
                escalation_recommended=parsed.escalation_recommendation,
            )

        category = self._map_text_to_category(cleaned)
        escalate = category in {
            SupportIssueCategory.DAMAGED_PRODUCT,
            SupportIssueCategory.MISSING_ITEM,
            SupportIssueCategory.INCORRECT_ITEM,
            SupportIssueCategory.PAYMENT_PROBLEM,
        }
        return IssueClassificationResult(
            category=category,
            summary=f"Customer reported {category.value.replace('_', ' ')}.",
            recommended_next_step=(
                "Create a support ticket or escalate to a human specialist."
                if escalate
                else "Provide verified policy guidance."
            ),
            escalation_recommended=escalate,
        )

    @staticmethod
    def _map_text_to_category(text: str) -> SupportIssueCategory:
        lowered = text.lower()
        if any(k in lowered for k in ("damaged", "broken", "cracked")):
            return SupportIssueCategory.DAMAGED_PRODUCT
        if any(k in lowered for k in ("missing item", "missing from", "didn't receive")):
            return SupportIssueCategory.MISSING_ITEM
        if any(k in lowered for k in ("wrong item", "incorrect item")):
            return SupportIssueCategory.INCORRECT_ITEM
        if any(k in lowered for k in ("payment", "charged", "billing", "card")):
            return SupportIssueCategory.PAYMENT_PROBLEM
        if any(k in lowered for k in ("delivery", "late", "delayed", "shipping")):
            return SupportIssueCategory.DELIVERY_PROBLEM
        if any(k in lowered for k in ("account", "login", "password", "profile")):
            return SupportIssueCategory.ACCOUNT_PROBLEM
        if any(k in lowered for k in ("refund", "money back")):
            return SupportIssueCategory.REFUND_PROBLEM
        if any(k in lowered for k in ("website", "checkout error", "bug")):
            return SupportIssueCategory.WEBSITE_PROBLEM
        if any(k in lowered for k in ("product", "defect", "quality")):
            return SupportIssueCategory.PRODUCT_PROBLEM
        if "?" in lowered or any(k in lowered for k in ("how", "what", "policy", "hours")):
            return SupportIssueCategory.GENERAL_QUESTION
        return SupportIssueCategory.OTHER
