"""Read-only Product Knowledge Agent tools backed by catalog, inventory, reviews, and RAG."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Protocol

from app.ai.agents.product.knowledge import (
    KnowledgeRetrieverPort,
    NullKnowledgeRetriever,
    sanitize_retrieved_documents,
)
from app.ai.agents.product.schemas import (
    KnowledgeSearchResult,
    ProductAvailabilitySummary,
    ProductComparisonAttribute,
    ProductComparisonResult,
    ProductReviewSummary,
)
from app.core.exceptions import NotFoundError
from app.modules.inventory.services import InventoryService
from app.modules.products.schemas import ProductFilter, ProductListResponse, ProductResponse
from app.modules.products.service import ProductService
from app.modules.reviews.service import ReviewService


class ProductToolsPort(Protocol):
    """Protocol for read-only Product Knowledge Agent backend operations."""

    async def search_products(
        self,
        *,
        search: str | None = None,
        brand: str | None = None,
        max_price: Decimal | None = None,
        page_size: int = 5,
    ) -> ProductListResponse: ...

    async def get_product_details(self, product_id: uuid.UUID) -> ProductResponse: ...

    async def compare_products(
        self, product_ids: list[uuid.UUID]
    ) -> ProductComparisonResult: ...

    async def get_product_availability(
        self, product_id: uuid.UUID
    ) -> ProductAvailabilitySummary: ...

    async def get_product_reviews(
        self, product_id: uuid.UUID
    ) -> ProductReviewSummary: ...

    async def search_knowledge(
        self,
        *,
        query: str,
        product_id: uuid.UUID | None = None,
        limit: int = 5,
    ) -> KnowledgeSearchResult: ...


class BackendProductTools:
    """Read-only tools delegating to ProductService, InventoryService, ReviewService, and RAG."""

    def __init__(
        self,
        *,
        product_service: ProductService,
        inventory_service: InventoryService | None = None,
        review_service: ReviewService | None = None,
        knowledge_retriever: KnowledgeRetrieverPort | None = None,
    ) -> None:
        self._products = product_service
        self._inventory = inventory_service
        self._reviews = review_service
        self._knowledge: KnowledgeRetrieverPort = (
            knowledge_retriever or NullKnowledgeRetriever()
        )

    async def search_products(
        self,
        *,
        search: str | None = None,
        brand: str | None = None,
        max_price: Decimal | None = None,
        page_size: int = 5,
    ) -> ProductListResponse:
        filters = ProductFilter(
            search=search,
            brand=brand,
            max_price=max_price,
            page=1,
            page_size=min(max(page_size, 1), 20),
        )
        return await self._products.list_products(
            filters,
            active_only=True,
            allow_sku_search=True,
        )

    async def get_product_details(self, product_id: uuid.UUID) -> ProductResponse:
        return await self._products.get_product(product_id, active_only=True)

    async def compare_products(
        self, product_ids: list[uuid.UUID]
    ) -> ProductComparisonResult:
        products: list[ProductResponse] = []
        for pid in product_ids[:4]:
            products.append(await self.get_product_details(pid))
        if len(products) < 2:
            raise NotFoundError("At least two valid active products are required to compare.")

        names = [p.name for p in products]
        all_meta_keys: list[str] = []
        for p in products:
            if p.metadata:
                for key in p.metadata:
                    if key not in all_meta_keys:
                        all_meta_keys.append(key)

        rows: list[ProductComparisonAttribute] = [
            ProductComparisonAttribute(
                attribute="price",
                values_by_product={
                    p.name: (
                        f"{p.sale_price} {p.currency} (list: {p.base_price} {p.currency})"
                        if p.sale_price is not None
                        else f"{p.base_price} {p.currency}"
                    )
                    for p in products
                },
            ),
            ProductComparisonAttribute(
                attribute="brand",
                values_by_product={p.name: p.brand or "Not specified" for p in products},
            ),
            ProductComparisonAttribute(
                attribute="average_rating",
                values_by_product={
                    p.name: f"{p.average_rating} ({p.review_count} reviews)"
                    for p in products
                },
            ),
        ]

        missing_attrs: list[str] = []
        for key in all_meta_keys:
            values: dict[str, str] = {}
            has_missing = False
            for p in products:
                val = p.metadata.get(key) if p.metadata else None
                if val is None or val == "":
                    values[p.name] = "Not available"
                    has_missing = True
                else:
                    values[p.name] = str(val)
            if has_missing:
                missing_attrs.append(key)
            rows.append(ProductComparisonAttribute(attribute=key, values_by_product=values))

        return ProductComparisonResult(
            product_names=names,
            attributes=rows,
            missing_attributes=missing_attrs,
        )

    async def get_product_availability(
        self, product_id: uuid.UUID
    ) -> ProductAvailabilitySummary:
        product = await self.get_product_details(product_id)
        if self._inventory is None:
            return ProductAvailabilitySummary(
                product_id=product.id,
                product_name=product.name,
                available=False,
                available_quantity=None,
                status="inventory_unavailable",
            )
        inv = await self._inventory.list_inventory(product_id=product.id, page=1, page_size=20)
        total_avail = sum(
            max(0, int(getattr(item, "available_quantity", 0))) for item in inv.items
        )
        is_avail = product.is_active and total_avail > 0
        return ProductAvailabilitySummary(
            product_id=product.id,
            product_name=product.name,
            available=is_avail,
            available_quantity=total_avail if inv.items else 0,
            status="in_stock" if is_avail else "out_of_stock",
        )

    async def get_product_reviews(
        self, product_id: uuid.UUID
    ) -> ProductReviewSummary:
        await self.get_product_details(product_id)
        if self._reviews is None:
            return ProductReviewSummary(
                product_id=product_id,
                average_rating=Decimal("0.00"),
                total_reviews=0,
                verified_purchase_count=0,
                sample_excerpts=[],
            )
        summary = await self._reviews.get_product_rating_summary(product_id=product_id)
        public_list = await self._reviews.list_public_reviews(
            product_id=product_id, page=1, page_size=3
        )
        excerpts = [
            f"[{r.rating}/5] {r.title or 'Review'}: {r.comment[:140]}"
            for r in public_list.items
            if r.comment
        ]
        return ProductReviewSummary(
            product_id=product_id,
            average_rating=summary.average_rating,
            total_reviews=summary.total_reviews,
            verified_purchase_count=summary.verified_purchase_count,
            sample_excerpts=excerpts,
        )

    async def search_knowledge(
        self,
        *,
        query: str,
        product_id: uuid.UUID | None = None,
        limit: int = 5,
    ) -> KnowledgeSearchResult:
        raw = await self._knowledge.search_knowledge(
            query=query, product_id=product_id, limit=limit
        )
        safe_docs, _ = sanitize_retrieved_documents(raw.documents, product_id=product_id)
        refs = [doc.source_ref for doc in safe_docs]
        return KnowledgeSearchResult(
            documents=safe_docs,
            source_references=refs,
            backend_available=raw.backend_available,
        )
