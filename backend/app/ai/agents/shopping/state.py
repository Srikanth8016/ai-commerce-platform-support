"""Typed state and conversation preference memory for Shopping Agent."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, TypedDict

from pydantic import BaseModel, Field

from app.ai.state.agent_state import ExecutionStatus


class ShoppingPreferences(BaseModel):
    """Conversation-scoped shopping preferences (never treated as DB facts)."""

    category: str | None = Field(default=None, max_length=120)
    search_keywords: list[str] = Field(default_factory=list, max_length=10)
    budget_min: Decimal | None = Field(default=None, ge=0)
    budget_max: Decimal | None = Field(default=None, ge=0)
    brand_preferences: list[str] = Field(default_factory=list, max_length=10)
    required_features: list[str] = Field(default_factory=list, max_length=10)
    excluded_features: list[str] = Field(default_factory=list, max_length=10)
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class ShoppingState(TypedDict, total=False):
    """Typed LangGraph state for the Shopping Agent."""

    execution_id: str
    correlation_id: str
    conversation_id: str
    user_id: str
    customer_message: str
    intent: str
    product_category: str | None
    search_keywords: list[str]
    budget_min: Decimal | None
    budget_max: Decimal | None
    brand_preferences: list[str]
    required_features: list[str]
    excluded_features: list[str]
    extracted_entities: dict[str, Any]
    matching_product_ids: list[str]
    product_results: list[dict[str, Any]]
    comparison_results: dict[str, Any] | None
    recommendation_results: list[dict[str, Any]]
    missing_information: list[str]
    clarification_prompt: str | None
    final_response: str | None
    execution_status: ExecutionStatus
    error_category: str | None
    error_message: str | None
