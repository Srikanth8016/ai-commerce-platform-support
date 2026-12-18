"""Secure Shopping Agent tools delegating strictly to backend domain services."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any, Protocol

from pydantic import BaseModel, Field

from app.core.exceptions import NotFoundError
from app.modules.categories.schemas import CategoryResponse
from app.modules.categories.service import CategoryService
from app.modules.inventory.services import InventoryService
from app.modules.products.schemas import (
    ProductFilter,
    ProductListResponse,
    ProductResponse,
)
from app.modules.products.service import ProductService


class ProductAvailabilityResult(BaseModel):
    """Verified product stock availability summary."""

    product_id: uuid.UUID
    available: bool
    available_quantity: int | None = None
    status: str


class ShoppingToolsPort(Protocol):
    """Protocol for Shopping Agent catalog/inventory tool operations."""

    async def search_products(
        self,
        *,
        search: str | None = None,
        category_id: uuid.UUID | None = None,
        brand: str | None = None,
        min_price: Decimal | None = None,
        max_price: Decimal | None = None,
        page: int = 1,
        page_size: int = 10,
    ) -> ProductListResponse: ...

    async def get_product_details(
        self, product_id: uuid.UUID
    ) -> ProductResponse: ...

    async def get_product_categories(self) -> list[CategoryResponse]: ...

    async def get_product_availability(
        self, product_id: uuid.UUID
    ) -> ProductAvailabilityResult: ...


class BackendShoppingTools:
    """Read-only catalog & inventory tools backed by existing FastAPI services."""

    def __init__(
        self,
        *,
        product_service: ProductService,
        category_service: CategoryService | None = None,
        inventory_service: InventoryService | None = None,
    ) -> None:
        self._products = product_service
        self._categories = category_service
        self._inventory = inventory_service

    async def search_products(
        self,
        *,
        search: str | None = None,
        category_id: uuid.UUID | None = None,
        brand: str | None = None,
        min_price: Decimal | None = None,
        max_price: Decimal | None = None,
        page: int = 1,
        page_size: int = 10,
    ) -> ProductListResponse:
        filters = ProductFilter(
            search=search,
            category_id=category_id,
            brand=brand,
            min_price=min_price,
            max_price=max_price,
            page=page,
            page_size=min(max(page_size, 1), 20),
        )
        return await self._products.list_products(
            filters,
            active_only=True,
            allow_sku_search=False,
        )

    async def get_product_details(
        self, product_id: uuid.UUID
    ) -> ProductResponse:
        return await self._products.get_product(product_id, active_only=True)

    async def get_product_categories(self) -> list[CategoryResponse]:
        if self._categories is None:
            return []
        return await self._categories.list_categories(active_only=True)

    async def get_product_availability(
        self, product_id: uuid.UUID
    ) -> ProductAvailabilityResult:
        product = await self.get_product_details(product_id)
        if self._inventory is None:
            return ProductAvailabilityResult(
                product_id=product.id,
                available=product.is_active and product.status == "active",
                available_quantity=None,
                status=product.status,
            )

        inv_list = await self._inventory.list_inventory(
            product_id=product.id,
            page=1,
            page_size=20,
        )
        total_avail = sum(
            max(0, int(getattr(item, "available_quantity", 0)))
            for item in inv_list.items
        )
        is_avail = product.is_active and (
            total_avail > 0 if inv_list.items else True
        )
        return ProductAvailabilityResult(
            product_id=product.id,
            available=is_avail,
            available_quantity=total_avail if inv_list.items else None,
            status="in_stock" if is_avail else "out_of_stock",
        )


async def fetch_products_for_comparison(
    tools: ShoppingToolsPort,
    product_ids: list[str],
) -> tuple[list[ProductResponse], list[str]]:
    """Retrieve valid ProductResponse records for comparison, flagging invalid IDs."""
    found: list[ProductResponse] = []
    invalid_ids: list[str] = []

    for raw_id in product_ids[:5]:
        try:
            parsed = uuid.UUID(raw_id)
            product = await tools.get_product_details(parsed)
            found.append(product)
        except (ValueError, NotFoundError):
            invalid_ids.append(raw_id)

    return found, invalid_ids


class ShoppingToolSummary(BaseModel):
    """Safe tool execution summary for observability."""

    tool_name: str
    item_count: int = Field(default=0, ge=0)
    extra: dict[str, Any] = Field(default_factory=dict)
