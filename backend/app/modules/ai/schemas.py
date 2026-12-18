"""Pydantic v2 schemas for AI shopping and support assistant endpoints."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


class AiStatusResponse(BaseModel):
    """Availability status of the backend AI assistant."""

    available: bool
    model: str | None = None


class AiChatRequest(BaseModel):
    """Customer message payload sent to the AI assistant."""

    message: str = Field(min_length=1, max_length=2000)
    conversation_id: str | None = Field(default=None, max_length=64)
    product_id: uuid.UUID | None = None
    order_id: uuid.UUID | None = None


class AiMessageResponse(BaseModel):
    """Single message in an AI conversation."""

    id: str
    role: Literal["user", "assistant"]
    content: str
    created_at: datetime


class AiProductRecommendation(BaseModel):
    """Verified product metadata grounded from the catalog."""

    id: uuid.UUID
    name: str
    brand: str | None = None
    base_price: Decimal
    sale_price: Decimal | None = None
    currency: str


class AiOrderReference(BaseModel):
    """Verified order summary belonging to the authenticated customer."""

    id: uuid.UUID
    order_number: str
    status: str
    payment_status: str
    total_amount: Decimal
    currency: str


class AiChatResponse(BaseModel):
    """Structured AI assistant response with grounded catalog and order references."""

    conversation_id: str
    message: AiMessageResponse
    recommended_products: list[AiProductRecommendation] = Field(default_factory=list)
    referenced_orders: list[AiOrderReference] = Field(default_factory=list)
    model: str


class AiConversationSummary(BaseModel):
    """Summary of a persisted customer AI conversation."""

    conversation_id: str
    title: str
    updated_at: datetime
    message_count: int


class AiConversationDetail(BaseModel):
    """Full conversation message history owned by the authenticated customer."""

    conversation_id: str
    title: str
    messages: list[AiMessageResponse]
