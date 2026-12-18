"""Typed LangGraph state definition for the Product Knowledge Agent."""

from __future__ import annotations

from typing import Any, Literal, TypedDict

ProductActionType = Literal[
    "product_lookup",
    "spec_lookup",
    "compare_products",
    "price_lookup",
    "availability_lookup",
    "reviews_lookup",
    "faq_rag",
    "recommend",
    "handoff",
    "escalate",
]


class ProductAgentState(TypedDict, total=False):
    """Bounded typed state passed through ProductAgent LangGraph nodes."""

    execution_id: str
    correlation_id: str
    conversation_id: str
    user_id: str
    customer_message: str
    detected_intent: str

    action_type: ProductActionType
    product_ids: list[str]
    search_query: str | None
    requested_attribute: str | None
    budget_max: str | None

    clarification_required: bool
    missing_information: list[str]
    clarification_prompt: str | None

    products_data: list[dict[str, Any]]
    availability_data: dict[str, Any] | None
    reviews_data: dict[str, Any] | None
    rag_documents: list[dict[str, Any]]
    source_references: list[str]
    retrieval_sources_used: list[str]

    handoff_to: str | None
    handoff_reason: str | None

    escalation_required: bool
    escalation_reason: str | None
    error_category: str | None
    error_message: str | None

    execution_status: str
    final_response: str
