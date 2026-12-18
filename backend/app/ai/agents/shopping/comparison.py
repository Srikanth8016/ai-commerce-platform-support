"""Verified product comparison builder handling missing specifications."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field

from app.ai.agents.shopping.ranking import get_effective_price
from app.modules.products.schemas import ProductResponse


class ProductComparisonItem(BaseModel):
    """Normalized comparison row for a single verified product."""

    product_id: str
    name: str
    brand: str
    price: Decimal
    currency: str
    available: bool
    average_rating: Decimal
    review_count: int
    specifications: dict[str, Any] = Field(default_factory=dict)


class ProductComparisonMatrix(BaseModel):
    """Structured comparison across multiple real product records."""

    items: list[ProductComparisonItem] = Field(default_factory=list)
    comparable_spec_keys: list[str] = Field(default_factory=list)
    missing_product_ids: list[str] = Field(default_factory=list)


class ProductComparisonService:
    """Builds normalized comparisons strictly from backend ProductResponse records."""

    def compare(
        self,
        products: list[ProductResponse],
        *,
        missing_product_ids: list[str] | None = None,
    ) -> ProductComparisonMatrix:
        spec_keys: list[str] = []
        for p in products:
            for key in p.metadata:
                if key not in spec_keys:
                    spec_keys.append(key)

        rows: list[ProductComparisonItem] = []
        for p in products:
            specs = {
                key: p.metadata.get(key, "Unavailable")
                for key in spec_keys
            }
            rows.append(
                ProductComparisonItem(
                    product_id=str(p.id),
                    name=p.name,
                    brand=p.brand or "Unavailable",
                    price=get_effective_price(p),
                    currency=p.currency,
                    available=p.is_active and p.status == "active",
                    average_rating=p.average_rating,
                    review_count=p.review_count,
                    specifications=specs,
                )
            )

        return ProductComparisonMatrix(
            items=rows,
            comparable_spec_keys=spec_keys,
            missing_product_ids=missing_product_ids or [],
        )
