"""Strict Pydantic v2 structured output schemas for AI agents."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from app.ai.agents.registry import default_agent_registry
from app.ai.llm.exceptions import LLMResponseValidationError


class _StrictAiSchema(BaseModel):
    """Base schema forbidding unknown fields and enforcing strict validation."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class EntityExtractionOutput(_StrictAiSchema):
    """Optional, bounded entity references extracted from customer messages."""

    product_name: str | None = Field(default=None, max_length=200)
    product_id: str | None = Field(default=None, max_length=64)
    order_number: str | None = Field(default=None, max_length=64)
    category: str | None = Field(default=None, max_length=120)
    customer_reference: str | None = Field(default=None, max_length=64)
    date_range: str | None = Field(default=None, max_length=80)


class IntentDetectionOutput(_StrictAiSchema):
    """Structured intent classification and entity extraction result."""

    intent: Literal[
        "shopping",
        "order",
        "support",
        "return",
        "refund",
        "product",
        "general",
    ]
    sub_intent: str | None = Field(default=None, max_length=100)
    confidence: float = Field(ge=0.0, le=1.0)
    entities: EntityExtractionOutput = Field(default_factory=EntityExtractionOutput)
    required_information: list[str] = Field(default_factory=list, max_length=10)
    explanation_summary: str = Field(min_length=1, max_length=500)


class AgentRoutingOutput(_StrictAiSchema):
    """Supervisor routing decision restricted to registered agent identifiers."""

    selected_agent: str = Field(min_length=1, max_length=64)
    routing_reason: str = Field(min_length=1, max_length=500)
    confidence: float = Field(ge=0.0, le=1.0)
    requires_human: bool = False
    missing_information: list[str] = Field(default_factory=list, max_length=10)

    @field_validator("selected_agent")
    @classmethod
    def _validate_registered_agent(cls, value: str) -> str:
        if default_agent_registry.get_agent(value) is None:
            raise ValueError(f"Unknown or unregistered agent identifier '{value}'.")
        return value


class ProductRecommendationOutput(_StrictAiSchema):
    """Structured product recommendation output (IDs verified by backend catalog)."""

    product_ids: list[str] = Field(default_factory=list, max_length=20)
    recommendation_reason: str = Field(min_length=1, max_length=600)
    comparison_attributes: list[str] = Field(default_factory=list, max_length=15)
    response_summary: str = Field(min_length=1, max_length=1200)


class OrderInquiryOutput(_StrictAiSchema):
    """Structured order inquiry framing (authoritative facts come from OrderService)."""

    order_reference: str | None = Field(default=None, max_length=64)
    requested_information: list[str] = Field(default_factory=list, max_length=10)
    response_summary: str = Field(min_length=1, max_length=1200)
    missing_information: list[str] = Field(default_factory=list, max_length=10)


class SupportResponseOutput(_StrictAiSchema):
    """Structured customer support response without authorization authority."""

    response_message: str = Field(min_length=1, max_length=2000)
    detected_issue: str = Field(min_length=1, max_length=200)
    recommended_next_step: str = Field(min_length=1, max_length=300)
    escalation_recommendation: bool = False


class EscalationOutput(_StrictAiSchema):
    """Structured escalation recommendation for human supervisor triage."""

    escalation_required: bool
    escalation_reason: str = Field(min_length=1, max_length=500)
    priority_suggestion: Literal["low", "medium", "high", "critical"]
    summary_for_human_agent: str = Field(min_length=1, max_length=1000)


def validate_structured_output[TOutput: BaseModel](
    schema: type[TOutput],
    raw_content: str,
) -> TOutput:
    """Parse and strictly validate raw LLM JSON against a Pydantic schema."""
    if not isinstance(raw_content, str) or not raw_content.strip():
        raise LLMResponseValidationError(
            f"Empty LLM output cannot be validated against {schema.__name__}."
        )
    try:
        return schema.model_validate_json(raw_content)
    except ValidationError as exc:
        raise LLMResponseValidationError(
            f"LLM output failed validation for {schema.__name__}."
        ) from exc
