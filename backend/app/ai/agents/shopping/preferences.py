"""Shopping preference extraction and conversation-scoped preference memory."""

from __future__ import annotations

import re
from decimal import Decimal

from app.ai.agents.shopping.state import ShoppingPreferences

_UNDER_PRICE_RE = re.compile(
    r"\b(?:under|below|less\s+than|max(?:imum)?)\s*[₹$€£]?\s*(\d[\d,]*)\b",
    re.IGNORECASE,
)
_MIN_PRICE_RE = re.compile(
    r"\b(?:above|over|at\s+least|min(?:imum)?)\s*[₹$€£]?\s*(\d[\d,]*)\b",
    re.IGNORECASE,
)
_FEATURE_HINTS = (
    "python",
    "programming",
    "gaming",
    "wireless",
    "bluetooth",
    "black",
    "white",
    "silver",
    "5g",
    "lightweight",
)


class InMemoryShoppingMemoryStore:
    """Conversation-scoped preference store (non-authoritative hints only)."""

    def __init__(self) -> None:
        self._store: dict[str, ShoppingPreferences] = {}

    def get(self, conversation_id: str) -> ShoppingPreferences | None:
        return self._store.get(conversation_id)

    def upsert(
        self, conversation_id: str, prefs: ShoppingPreferences
    ) -> ShoppingPreferences:
        existing = self._store.get(conversation_id)
        if existing is None:
            self._store[conversation_id] = prefs
            return prefs

        merged = ShoppingPreferences(
            category=prefs.category or existing.category,
            search_keywords=prefs.search_keywords or existing.search_keywords,
            budget_min=(
                prefs.budget_min
                if prefs.budget_min is not None
                else existing.budget_min
            ),
            budget_max=(
                prefs.budget_max
                if prefs.budget_max is not None
                else existing.budget_max
            ),
            brand_preferences=(
                prefs.brand_preferences or existing.brand_preferences
            ),
            required_features=list(
                dict.fromkeys([*existing.required_features, *prefs.required_features])
            )[:10],
            excluded_features=list(
                dict.fromkeys([*existing.excluded_features, *prefs.excluded_features])
            )[:10],
        )
        self._store[conversation_id] = merged
        return merged


class ShoppingPreferenceExtractor:
    """Extracts budget, keywords, and feature hints from customer messages."""

    def extract(self, message: str) -> ShoppingPreferences:
        budget_max: Decimal | None = None
        budget_min: Decimal | None = None

        max_match = _UNDER_PRICE_RE.search(message)
        if max_match:
            budget_max = Decimal(max_match.group(1).replace(",", ""))

        min_match = _MIN_PRICE_RE.search(message)
        if min_match:
            budget_min = Decimal(min_match.group(1).replace(",", ""))

        lowered = message.lower()
        features = [hint for hint in _FEATURE_HINTS if hint in lowered]
        stop_words = {
            "find",
            "show",
            "recommend",
            "compare",
            "under",
            "below",
            "for",
            "the",
            "with",
        }
        keywords = [
            word.strip(".,?!\"'")
            for word in message.split()
            if len(word.strip(".,?!\"'")) > 2 and word.lower() not in stop_words
        ][:5]

        return ShoppingPreferences(
            search_keywords=keywords,
            budget_min=budget_min,
            budget_max=budget_max,
            required_features=features,
        )
