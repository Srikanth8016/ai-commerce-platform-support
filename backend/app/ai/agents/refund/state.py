"""Typed LangGraph state definition for the Refund Agent."""

from __future__ import annotations

from typing import Any, Literal, TypedDict

RefundActionType = Literal[
    "policy_lookup",
    "check_eligibility",
    "request_refund",
    "track_refund",
    "handoff",
    "escalate",
]


class RefundAgentState(TypedDict, total=False):
    """Bounded typed state passed through RefundAgent LangGraph nodes."""

    execution_id: str
    correlation_id: str
    conversation_id: str
    user_id: str
    customer_message: str
    detected_intent: str

    verified_customer_id: str | None
    order_reference: str | None
    return_reference: str | None
    refund_reference: str | None
    refund_reason: str | None
    action_type: RefundActionType

    clarification_required: bool
    missing_information: list[str]
    clarification_prompt: str | None

    policy_info: dict[str, Any] | None
    eligibility_result: dict[str, Any] | None
    refund_details: dict[str, Any] | None
    refund_list: list[dict[str, Any]]

    requires_approval: bool
    approval_reference: str | None
    approval_reason: str | None

    handoff_to: str | None
    handoff_reason: str | None

    escalation_required: bool
    escalation_reason: str | None
    error_category: str | None
    error_message: str | None

    execution_status: str
    final_response: str
