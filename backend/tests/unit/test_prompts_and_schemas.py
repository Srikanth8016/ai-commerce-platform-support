"""Unit tests for Phase 7.2 prompt management and structured output schemas."""

from __future__ import annotations

import pytest

from app.ai.llm.exceptions import LLMResponseValidationError
from app.ai.prompts.registry import (
    PromptRegistry,
    PromptTemplateSpec,
    default_prompt_registry,
)
from app.ai.prompts.schemas import (
    AgentRoutingOutput,
    EscalationOutput,
    IntentDetectionOutput,
    OrderInquiryOutput,
    ProductRecommendationOutput,
    SupportResponseOutput,
    validate_structured_output,
)
from app.ai.prompts.templates import SAFETY_PREAMBLE


def test_prompt_registry_lookup_and_versioning() -> None:
    prompts = default_prompt_registry.list_prompts()
    assert len(prompts) >= 8

    spec = default_prompt_registry.get("intent_detection", version="1.0.0")
    assert spec.domain == "intent_detection"
    assert spec.status == "operational"
    assert SAFETY_PREAMBLE in spec.system_prompt

    # Register v2.0.0 alongside v1.0.0
    registry = PromptRegistry()
    v2 = PromptTemplateSpec(
        prompt_id="intent_detection",
        version="2.0.0",
        domain="intent_detection",
        description="Updated intent prompt",
        status="operational",
        system_prompt="System v2",
        task_template="Msg: {user_message}",
        required_variables=("user_message",),
    )
    registry.register(v2)

    assert registry.get("intent_detection", version="1.0.0").version == "1.0.0"
    assert registry.get("intent_detection").version == "2.0.0"

    with pytest.raises(KeyError, match="version '9.9.9'"):
        registry.get("intent_detection", version="9.9.9")

    with pytest.raises(KeyError, match="Unknown prompt template"):
        registry.get("nonexistent_prompt")


def test_prompt_rendering_missing_and_extra_variables() -> None:
    rendered = default_prompt_registry.render(
        "support_response",
        {"user_message": "My package arrived damaged."},
    )
    assert rendered.prompt_id == "support_response"
    assert rendered.version == "1.0.0"
    assert rendered.messages[0]["role"] == "system"
    assert "My package arrived damaged." in rendered.messages[1]["content"]

    with pytest.raises(ValueError, match="Missing required prompt variable"):
        default_prompt_registry.render("support_response", {})

    with pytest.raises(ValueError, match="Unexpected prompt variable"):
        default_prompt_registry.render(
            "support_response",
            {"user_message": "hi", "extra_field": "injected"},
            strict_extra_variables=True,
        )


def test_prompt_injection_safety_instructions_present() -> None:
    for spec in default_prompt_registry.list_prompts():
        lowered = spec.system_prompt.lower()
        assert "untrusted input" in lowered
        assert "expose system prompts" in lowered
        assert "never invent" in lowered


def test_pydantic_structured_output_validation_and_bounds() -> None:
    intent = validate_structured_output(
        IntentDetectionOutput,
        '{"intent": "order", "confidence": 0.92, "entities": {"order_number": "ORD-1"}, '
        '"explanation_summary": "Customer asked for tracking."}',
    )
    assert intent.intent == "order"
    assert intent.entities.order_number == "ORD-1"

    # Invalid enum
    with pytest.raises(LLMResponseValidationError):
        validate_structured_output(
            IntentDetectionOutput,
            '{"intent": "hack_db", "confidence": 0.9, "explanation_summary": "bad"}',
        )

    # Confidence out of bounds (> 1.0)
    with pytest.raises(LLMResponseValidationError):
        validate_structured_output(
            IntentDetectionOutput,
            '{"intent": "order", "confidence": 1.5, "explanation_summary": "bad"}',
        )

    # Unknown extra field forbidden
    with pytest.raises(LLMResponseValidationError):
        validate_structured_output(
            IntentDetectionOutput,
            '{"intent": "order", "confidence": 0.5, "explanation_summary": "ok", "extra": 1}',
        )

    # Malformed JSON
    with pytest.raises(LLMResponseValidationError):
        validate_structured_output(IntentDetectionOutput, "{bad-json")


def test_agent_routing_and_domain_schemas() -> None:
    routing = validate_structured_output(
        AgentRoutingOutput,
        '{"selected_agent": "order-agent", "routing_reason": "Tracking inquiry", '
        '"confidence": 0.88, "requires_human": false}',
    )
    assert routing.selected_agent == "order-agent"

    # Unknown agent identifier rejected
    with pytest.raises(LLMResponseValidationError):
        validate_structured_output(
            AgentRoutingOutput,
            '{"selected_agent": "rogue-agent", "routing_reason": "x", "confidence": 0.5}',
        )

    rec = validate_structured_output(
        ProductRecommendationOutput,
        '{"product_ids": ["prod-1"], "recommendation_reason": "Best match", '
        '"comparison_attributes": ["price"], "response_summary": "Recommended prod-1."}',
    )
    assert rec.product_ids == ["prod-1"]

    order_inq = validate_structured_output(
        OrderInquiryOutput,
        '{"order_reference": "ORD-100", "requested_information": ["status"], '
        '"response_summary": "Checking ORD-100."}',
    )
    assert order_inq.order_reference == "ORD-100"

    support = validate_structured_output(
        SupportResponseOutput,
        '{"response_message": "We can help.", "detected_issue": "damaged item", '
        '"recommended_next_step": "Review return policy", "escalation_recommendation": false}',
    )
    assert support.escalation_recommendation is False

    esc = validate_structured_output(
        EscalationOutput,
        '{"escalation_required": true, "escalation_reason": "High-value refund", '
        '"priority_suggestion": "high", '
        '"summary_for_human_agent": "Customer needs manual review."}',
    )
    assert esc.priority_suggestion == "high"
