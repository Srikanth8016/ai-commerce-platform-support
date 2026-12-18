"""Isolated unit tests for Phase 7.5 Shopping Agent."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from app.ai.agents.base import (
    SpecializedAgentHandlerRegistry,
    SpecializedAgentRequest,
)
from app.ai.agents.registry import AgentRegistry
from app.ai.agents.shopping import ShoppingAgent, register_shopping_agent
from app.ai.agents.shopping.comparison import ProductComparisonService
from app.ai.agents.shopping.ranking import ProductRecommendationEngine
from app.ai.agents.shopping.state import ShoppingPreferences
from app.ai.agents.shopping.tools import ProductAvailabilityResult
from app.ai.graphs.supervisor_graph import SupervisorOrchestrator
from app.ai.routing.taxonomy import CustomerIntent
from app.core.exceptions import NotFoundError
from app.modules.categories.schemas import CategoryResponse
from app.modules.products.schemas import ProductListResponse, ProductResponse


def _make_product(
    *,
    pid: uuid.UUID | None = None,
    name: str,
    brand: str = "Acme",
    base_price: str = "499.00",
    sale_price: str | None = None,
    currency: str = "USD",
    is_active: bool = True,
    status: str = "active",
    rating: str = "4.5",
    reviews: int = 12,
    metadata: dict[str, object] | None = None,
) -> ProductResponse:
    now = datetime.now(UTC)
    return ProductResponse(
        id=pid or uuid.uuid4(),
        name=name,
        slug=name.lower().replace(" ", "-"),
        description=f"{name} description",
        short_description=f"{name} short",
        sku=f"SKU-{uuid.uuid4().hex[:6].upper()}",
        brand=brand,
        base_price=Decimal(base_price),
        sale_price=Decimal(sale_price) if sale_price else None,
        currency=currency,
        status=status,
        is_featured=False,
        is_active=is_active,
        metadata=metadata or {},
        category_ids=[],
        images=[],
        variants=[],
        average_rating=Decimal(rating),
        review_count=reviews,
        created_at=now,
        updated_at=now,
        created_by=None,
        updated_by=None,
    )


class _FakeShoppingTools:
    def __init__(
        self,
        products: list[ProductResponse],
        *,
        fail_search: bool = False,
    ) -> None:
        self._products = {p.id: p for p in products}
        self._fail_search = fail_search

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
        if self._fail_search:
            raise RuntimeError("Catalog DB unavailable")

        matched = list(self._products.values())
        if max_price is not None:
            matched = [
                p
                for p in matched
                if (p.sale_price or p.base_price) <= max_price
            ]
        if min_price is not None:
            matched = [
                p
                for p in matched
                if (p.sale_price or p.base_price) >= min_price
            ]
        if brand is not None:
            matched = [p for p in matched if (p.brand or "").lower() == brand.lower()]

        return ProductListResponse(
            items=matched[:page_size],
            total=len(matched),
            page=page,
            page_size=page_size,
            total_pages=1 if matched else 0,
        )

    async def get_product_details(self, product_id: uuid.UUID) -> ProductResponse:
        if product_id not in self._products:
            raise NotFoundError("Product not found.")
        return self._products[product_id]

    async def get_product_categories(self) -> list[CategoryResponse]:
        return []

    async def get_product_availability(
        self, product_id: uuid.UUID
    ) -> ProductAvailabilityResult:
        p = await self.get_product_details(product_id)
        avail = p.is_active and p.status == "active"
        return ProductAvailabilityResult(
            product_id=p.id,
            available=avail,
            available_quantity=5 if avail else 0,
            status="in_stock" if avail else "out_of_stock",
        )


def test_recommendation_ranking_and_comparison() -> None:
    p1 = _make_product(
        name="DevBook Python Pro",
        brand="TechCo",
        base_price="900.00",
        rating="4.8",
        reviews=40,
        metadata={"ram": "16GB", "os": "Linux"},
    )
    p2 = _make_product(
        name="OfficeBook Lite",
        brand="BasicCo",
        base_price="1200.00",
        is_active=False,
        status="draft",
        rating="4.2",
        reviews=5,
        metadata={"ram": "8GB"},
    )

    engine = ProductRecommendationEngine()
    ranked = engine.rank(
        [p2, p1],
        ShoppingPreferences(
            budget_max=Decimal("1000"),
            required_features=["python"],
        ),
    )
    assert ranked[0].product_id == str(p1.id)
    assert ranked[0].available is True

    matrix = ProductComparisonService().compare([p1, p2], missing_product_ids=["bad-id"])
    assert len(matrix.items) == 2
    assert matrix.items[1].specifications["os"] == "Unavailable"
    assert matrix.missing_product_ids == ["bad-id"]


async def test_shopping_agent_search_comparison_details_and_clarification() -> None:
    p1 = _make_product(name="Phone Alpha", base_price="24999.00", currency="INR")
    p2 = _make_product(name="Phone Beta", base_price="35000.00", currency="INR")
    agent = ShoppingAgent(tools=_FakeShoppingTools([p1, p2]))

    # 1. Budget-filtered search
    res_search = await agent.execute(
        SpecializedAgentRequest(
            execution_id="e1",
            correlation_id="c1",
            conversation_id="conv-shop",
            user_id="u1",
            user_message="Find a smartphone under ₹30,000",
            intent=CustomerIntent.PRODUCT_SEARCH,
        )
    )
    assert str(p1.id) in res_search.source_references
    assert str(p2.id) not in res_search.source_references

    # 2. Comparison
    res_cmp = await agent.execute(
        SpecializedAgentRequest(
            execution_id="e2",
            correlation_id="c2",
            conversation_id="conv-cmp",
            user_id="u1",
            user_message=f"Compare {p1.id} and {p2.id}",
            intent=CustomerIntent.PRODUCT_COMPARISON,
        )
    )
    assert "Product Comparison:" in res_cmp.response_text
    assert str(p1.id) in res_cmp.source_references
    assert str(p2.id) in res_cmp.source_references

    # 3. Availability / Details
    res_avail = await agent.execute(
        SpecializedAgentRequest(
            execution_id="e3",
            correlation_id="c3",
            conversation_id="conv-avail",
            user_id="u1",
            user_message=f"Is {p1.id} available?",
            intent=CustomerIntent.PRODUCT_AVAILABILITY,
        )
    )
    assert "5 units available" in res_avail.response_text

    # 4. Clarification on underspecified recommendation
    res_clarify = await agent.execute(
        SpecializedAgentRequest(
            execution_id="e4",
            correlation_id="c4",
            conversation_id="conv-clarify",
            user_id="u1",
            user_message="Recommend a phone.",
            intent=CustomerIntent.PRODUCT_RECOMMENDATION,
        )
    )
    assert "budget" in res_clarify.response_text.lower()

    # 5. Empty search results
    empty_agent = ShoppingAgent(tools=_FakeShoppingTools([]))
    res_empty = await empty_agent.execute(
        SpecializedAgentRequest(
            execution_id="e5",
            correlation_id="c5",
            conversation_id="conv-empty",
            user_id="u1",
            user_message="Find quantum shoes under 100",
            intent=CustomerIntent.PRODUCT_SEARCH,
        )
    )
    assert "No active products matched" in res_empty.response_text


async def test_shopping_agent_supervisor_integration_and_failure() -> None:
    p1 = _make_product(name="Wireless Headphones", base_price="199.00")
    reg = AgentRegistry()
    handlers = SpecializedAgentHandlerRegistry()
    register_shopping_agent(
        registry=reg,
        handlers=handlers,
        tools=_FakeShoppingTools([p1]),
    )
    sup = SupervisorOrchestrator(registry=reg, handlers=handlers)

    resp = await sup.run(
        conversation_id="conv-sup-1",
        user_id="u1",
        user_message="Find wireless headphones",
    )
    assert resp.execution_status == "completed"
    assert resp.selected_agent == "shopping-agent"
    assert str(p1.id) in resp.source_references

    # Tool failure -> Supervisor escalates safely
    reg_fail = AgentRegistry()
    handlers_fail = SpecializedAgentHandlerRegistry()
    register_shopping_agent(
        registry=reg_fail,
        handlers=handlers_fail,
        tools=_FakeShoppingTools([p1], fail_search=True),
    )
    sup_fail = SupervisorOrchestrator(registry=reg_fail, handlers=handlers_fail)
    resp_fail = await sup_fail.run(
        conversation_id="conv-sup-2",
        user_id="u1",
        user_message="Find wireless headphones",
    )
    assert resp_fail.execution_status == "escalated"
    assert resp_fail.error_category == "RuntimeError"
