"""Typed state for Return Agent orchestration."""

from __future__ import annotations

from typing import Any, TypedDict

from app.ai.state.agent_state import ExecutionStatus


class ReturnAgentState(TypedDict, total=False):
    """Typed LangGraph state for Return Agent inquiries and submissions."""

    execution_id: str
    correlation_id: str
    conversation_id: str
    user_id: str
    verified_customer_id: str | None
    customer_message: str
    detected_intent: str
    action_type: str
    order_reference: str | None
    return_reference: str | None
    return_reason: str | None
    order_item_id: str | None
    quantity: int | None
    policy_summary: dict[str, Any] | None
    eligibility_result: dict[str, Any] | None
    return_request_details: dict[str, Any] | None
    missing_information: list[str]
    clarification_required: bool
    clarification_prompt: str | None
    escalation_required: bool
    escalation_reason: str | None
    handoff_to: str | None
    handoff_reason: str | None
    final_response: str | None
    execution_status: ExecutionStatus
    error_category: str | None
    error_message: str | None
