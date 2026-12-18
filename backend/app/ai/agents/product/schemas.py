"""Pydantic v2 schemas for Product Knowledge Agent, RAG, and comparisons."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field


class ProductAvailabilitySummary(BaseModel):
    """Authoritative live inventory availability for a product or variant."""

    product_id: uuid.UUID
    product_name: str
    available: bool
    available_quantity: int | None = None
    status: str


class ProductReviewSummary(BaseModel):
    """Aggregated approved, visible reviews without private reviewer PII."""

    product_id: uuid.UUID
    average_rating: Decimal
    total_reviews: int
    verified_purchase_count: int
    sample_excerpts: list[str] = Field(default_factory=list)


class ProductComparisonAttribute(BaseModel):
    """Single attribute row in a factual product comparison."""

    attribute: str
    values_by_product: dict[str, str]


class ProductComparisonResult(BaseModel):
    """Structured comparison across two or more catalog products."""

    product_names: list[str]
    attributes: list[ProductComparisonAttribute]
    missing_attributes: list[str] = Field(default_factory=list)


class KnowledgeDocument(BaseModel):
    """Approved product knowledge / FAQ document chunk returned by RAG."""

    doc_id: str
    title: str
    content: str
    source_ref: str
    product_id: uuid.UUID | None = None
    is_published: bool = True
    visibility: str = "public"
    score: float = 0.0
    metadata: dict[str, Any] = Field(default_factory=dict)


class KnowledgeSearchResult(BaseModel):
    """Filtered RAG retrieval output preserving source references."""

    documents: list[KnowledgeDocument] = Field(default_factory=list)
    source_references: list[str] = Field(default_factory=list)
    backend_available: bool = True
