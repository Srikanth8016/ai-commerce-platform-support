"""Reusable entity extraction preserving raw values without inventing records."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field

_ORDER_NUM_RE = re.compile(r"(?<!\w)(ORD-[A-Za-z0-9\-]{2,32}|#\d{3,16})\b", re.IGNORECASE)
_PRODUCT_ID_RE = re.compile(
    r"\b(prod-[A-Za-z0-9\-]{1,32}|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})\b",
    re.IGNORECASE,
)
_EXPLICIT_QTY_RE = re.compile(r"\b(?:qty|quantity)\s*[:=]?\s*(\d{1,3})\b", re.IGNORECASE)


class ExtractedEntity(BaseModel):
    """Single extracted entity explicitly marked as unverified against backend DB."""

    entity_type: str
    raw_value: str
    normalized_value: str | None = None
    verified: Literal[False] = False


class ExtractedEntitiesBundle(BaseModel):
    """Structured entity bundle extracted from customer input."""

    product_name: str | None = Field(default=None, max_length=200)
    product_id: str | None = Field(default=None, max_length=64)
    order_number: str | None = Field(default=None, max_length=64)
    product_category: str | None = Field(default=None, max_length=120)
    date_range: str | None = Field(default=None, max_length=80)
    customer_reference: str | None = Field(default=None, max_length=64)
    quantity: int | None = Field(default=None, ge=1, le=999)
    return_reason: str | None = Field(default=None, max_length=200)
    issue_category: str | None = Field(default=None, max_length=120)
    entities: list[ExtractedEntity] = Field(default_factory=list)


class EntityExtractorService:
    """Extracts and validates entity formats without fabricating identifiers."""

    def extract(
        self,
        message: str,
        *,
        llm_entities: dict[str, str | int | None] | None = None,
    ) -> ExtractedEntitiesBundle:
        """Combine deterministic regex extraction with optional LLM entity hints."""
        extracted_list: list[ExtractedEntity] = []
        llm_data = llm_entities or {}

        order_match = _ORDER_NUM_RE.search(message)
        order_number = (
            order_match.group(1).upper()
            if order_match
            else self._clean_str(llm_data.get("order_number"), max_len=64)
        )
        if order_number:
            extracted_list.append(
                ExtractedEntity(
                    entity_type="order_number",
                    raw_value=order_match.group(1) if order_match else order_number,
                    normalized_value=order_number.lstrip("#"),
                )
            )

        prod_match = _PRODUCT_ID_RE.search(message)
        product_id = (
            prod_match.group(1)
            if prod_match
            else self._clean_str(llm_data.get("product_id"), max_len=64)
        )
        if product_id:
            extracted_list.append(
                ExtractedEntity(
                    entity_type="product_id",
                    raw_value=prod_match.group(1) if prod_match else product_id,
                    normalized_value=product_id,
                )
            )

        quantity = self._extract_quantity(message, llm_data.get("quantity"))
        if quantity is not None:
            extracted_list.append(
                ExtractedEntity(
                    entity_type="quantity",
                    raw_value=str(quantity),
                    normalized_value=str(quantity),
                )
            )

        product_name = self._clean_str(llm_data.get("product_name"), max_len=200)
        if product_name:
            extracted_list.append(
                ExtractedEntity(
                    entity_type="product_name",
                    raw_value=product_name,
                    normalized_value=product_name.lower(),
                )
            )

        product_category = self._clean_str(llm_data.get("category"), max_len=120)
        date_range = self._clean_str(llm_data.get("date_range"), max_len=80)
        customer_reference = self._clean_str(
            llm_data.get("customer_reference"), max_len=64
        )
        return_reason = self._clean_str(llm_data.get("return_reason"), max_len=200)
        issue_category = self._clean_str(llm_data.get("issue_category"), max_len=120)

        return ExtractedEntitiesBundle(
            product_name=product_name,
            product_id=product_id,
            order_number=order_number,
            product_category=product_category,
            date_range=date_range,
            customer_reference=customer_reference,
            quantity=quantity,
            return_reason=return_reason,
            issue_category=issue_category,
            entities=extracted_list,
        )

    @staticmethod
    def _clean_str(value: object, *, max_len: int) -> str | None:
        if not isinstance(value, str):
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        return cleaned[:max_len]

    @staticmethod
    def _extract_quantity(message: str, llm_qty: object) -> int | None:
        match = _EXPLICIT_QTY_RE.search(message)
        if match:
            val = int(match.group(1))
            return val if 1 <= val <= 999 else None
        if isinstance(llm_qty, int) and 1 <= llm_qty <= 999:
            return llm_qty
        return None
