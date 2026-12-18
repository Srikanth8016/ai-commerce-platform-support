"""Typed state for Order Agent orchestration."""

from __future__ import annotations

from typing import Any, TypedDict

from app.ai.state.agent_state import ExecutionStatus


class OrderAgentState(TypedDict, total=False):
    """Typed LangGraph state for Order Agent inquiries."""

    execution_id: str
    correlation_id: str
    conversation_id: str
    user_id: str
    verified_customer_id: str | None
    customer_message: str
    detected_intent: str
    order_reference: str | None
    extracted_entities: dict[str, Any]
    order_details: dict[str, Any] | None
    shipment_details: list[dict[str, Any]]
    tracking_information: list[dict[str, Any]]
    payment_details: list[dict[str, Any]]
    shipment_unavailable: bool
    payment_unavailable: bool
    missing_information: list[str]
    clarification_required: bool
    clarification_prompt: str | None
    final_response: str | None
    execution_status: ExecutionStatus
    error_category: str | None
    error_message: str | None
