"""Deterministic, explainable product recommendation ranking engine."""

from __future__ import annotations

from decimal import Decimal

from pydantic import BaseModel, Field

from app.ai.agents.shopping.state import ShoppingPreferences
from app.modules.products.schemas import ProductResponse


class RankingWeights(BaseModel):
    """Centralized weights for deterministic product scoring."""

    budget_match: float = Field(default=0.35, ge=0.0, le=1.0)
    availability: float = Field(default=0.25, ge=0.0, le=1.0)
    rating: float = Field(default=0.20, ge=0.0, le=1.0)
    feature_match: float = Field(default=0.20, ge=0.0, le=1.0)


class RankedProduct(BaseModel):
    """Verified product paired with deterministic ranking score and reasons."""

    product_id: str
    name: str
    brand: str | None = None
    effective_price: Decimal
    currency: str
    available: bool
    average_rating: Decimal
    review_count: int
    score: float
    match_reasons: list[str] = Field(default_factory=list)


def get_effective_price(product: ProductResponse) -> Decimal:
    """Return sale_price when set, otherwise base_price."""
    return product.sale_price if product.sale_price is not None else product.base_price


class ProductRecommendationEngine:
    """Ranks verified catalog products deterministically without LLM score invention."""

    def __init__(self, *, weights: RankingWeights | None = None) -> None:
        self._weights = weights or RankingWeights()

    def rank(
        self,
        products: list[ProductResponse],
        preferences: ShoppingPreferences,
        *,
        availability_map: dict[str, bool] | None = None,
        limit: int = 5,
    ) -> list[RankedProduct]:
        avail_lookup = availability_map or {}
        scored: list[RankedProduct] = []

        for product in products:
            pid = str(product.id)
            available = avail_lookup.get(
                pid,
                product.is_active and product.status == "active",
            )
            price = get_effective_price(product)
            reasons: list[str] = []
            score = 0.0

            # 1. Availability (available products always outrank unavailable)
            if available:
                score += self._weights.availability
                reasons.append("In stock")

            # 2. Budget fit
            in_budget = True
            if preferences.budget_max is not None and price > preferences.budget_max:
                in_budget = False
            if preferences.budget_min is not None and price < preferences.budget_min:
                in_budget = False
            if in_budget and (
                preferences.budget_max is not None or preferences.budget_min is not None
            ):
                score += self._weights.budget_match
                reasons.append(f"Within budget ({product.currency} {price})")
            elif in_budget:
                score += self._weights.budget_match * 0.5

            # 3. Rating (normalized 0..5 -> 0..1)
            rating_norm = min(float(product.average_rating) / 5.0, 1.0)
            score += self._weights.rating * rating_norm
            if product.review_count > 0:
                reasons.append(
                    f"Rated {product.average_rating}/5 ({product.review_count} reviews)"
                )

            # 4. Feature & brand match against verified text/metadata
            haystack = " ".join(
                [
                    product.name,
                    product.brand or "",
                    product.short_description or "",
                    str(product.metadata),
                ]
            ).lower()

            if preferences.excluded_features and any(
                ex.lower() in haystack for ex in preferences.excluded_features
            ):
                continue

            matched_features = [
                feat
                for feat in preferences.required_features
                if feat.lower() in haystack
            ]
            if preferences.required_features:
                ratio = len(matched_features) / len(preferences.required_features)
                score += self._weights.feature_match * ratio
                if matched_features:
                    reasons.append(f"Matches: {', '.join(matched_features)}")
            elif (
                preferences.brand_preferences
                and product.brand
                and any(
                    b.lower() == product.brand.lower()
                    for b in preferences.brand_preferences
                )
            ):
                score += self._weights.feature_match
                reasons.append(f"Preferred brand: {product.brand}")

            scored.append(
                RankedProduct(
                    product_id=pid,
                    name=product.name,
                    brand=product.brand,
                    effective_price=price,
                    currency=product.currency,
                    available=available,
                    average_rating=product.average_rating,
                    review_count=product.review_count,
                    score=round(score, 4),
                    match_reasons=reasons,
                )
            )

        scored.sort(key=lambda item: (item.available, item.score), reverse=True)
        return scored[:limit]
