"""Typed state for Support Agent orchestration."""

from __future__ import annotations

from typing import Any, TypedDict

from app.ai.state.agent_state import ExecutionStatus


class SupportAgentState(TypedDict, total=False):
    """Typed LangGraph state for Support Agent inquiries and complaints."""

    execution_id: str
    correlation_id: str
    conversation_id: str
    user_id: str
    verified_customer_id: str | None
    customer_message: str
    detected_intent: str
    issue_category: str
    issue_summary: str
    order_reference: str | None
    ticket_reference: str | None
    ticket_status: str | None
    action_type: str
    extracted_entities: dict[str, Any]
    missing_information: list[str]
    clarification_required: bool
    clarification_prompt: str | None
    escalation_required: bool
    escalation_reason: str | None
    escalation_reference: str | None
    handoff_to: str | None
    handoff_reason: str | None
    final_response: str | None
    execution_status: ExecutionStatus
    error_category: str | None
    error_message: str | None
