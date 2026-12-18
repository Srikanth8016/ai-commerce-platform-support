"""Typed e-commerce tool registration backed strictly by existing backend ports."""

from __future__ import annotations

import uuid
from typing import Any

from pydantic import BaseModel, Field

from app.ai.agents.order.tools import OrderToolsPort
from app.ai.agents.product.tools import ProductToolsPort
from app.ai.agents.refund.tools import RefundToolsPort
from app.ai.agents.returns.tools import ReturnToolsPort
from app.ai.agents.support.tools import SupportToolsPort
from app.ai.rag.models import KnowledgeAccessScope
from app.ai.rag.retrieval import RagRetrievalService
from app.ai.rag.retrieval_schemas import RetrievalFilter
from app.ai.tools.registry import (
    CentralToolRegistry,
    ToolDefinition,
    ToolExecutionContext,
)
from app.core.exceptions import ForbiddenError


class _ProductLookupIn(BaseModel):
    product_id: uuid.UUID


class _ProductLookupOut(BaseModel):
    id: uuid.UUID
    name: str
    sku: str
    base_price: str
    sale_price: str | None = None
    currency: str


class _InventoryLookupOut(BaseModel):
    product_id: uuid.UUID
    product_name: str
    available: bool
    available_quantity: int | None = None
    status: str


class _OrderLookupIn(BaseModel):
    order_number: str = Field(min_length=2, max_length=64)


class _OrderLookupOut(BaseModel):
    id: uuid.UUID
    order_number: str
    status: str
    payment_status: str
    total_amount: str
    currency: str


class _ReturnEligibilityIn(BaseModel):
    order_number: str = Field(min_length=2, max_length=64)


class _ReturnEligibilityOut(BaseModel):
    eligible: bool
    order_number: str | None = None
    reasons: list[str] = Field(default_factory=list)
    next_steps: str


class _RefundEligibilityOut(BaseModel):
    eligible: bool
    order_number: str | None = None
    refundable_amount: str
    currency: str
    requires_human_approval: bool
    next_steps: str


class _SupportTicketCreateIn(BaseModel):
    category: str = Field(min_length=2, max_length=64)
    subject: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=5, max_length=2000)
    order_reference: str | None = None


class _SupportTicketOut(BaseModel):
    ticket_id: str
    status: str
    subject: str


class _KnowledgeSearchIn(BaseModel):
    query: str = Field(min_length=2, max_length=500)
    product_id: uuid.UUID | None = None
    top_k: int = Field(default=5, ge=1, le=10)


class _KnowledgeSearchOut(BaseModel):
    evidence_count: int
    source_references: list[str] = Field(default_factory=list)
    insufficient_evidence: bool


def _require_user_uuid(ctx: ToolExecutionContext) -> uuid.UUID:
    if not ctx.user_id:
        raise ForbiddenError("Authenticated customer identity is required.")
    return uuid.UUID(ctx.user_id)


def register_default_ecommerce_tools(
    *,
    registry: CentralToolRegistry,
    product_tools: ProductToolsPort | None = None,
    order_tools: OrderToolsPort | None = None,
    return_tools: ReturnToolsPort | None = None,
    refund_tools: RefundToolsPort | None = None,
    support_tools: SupportToolsPort | None = None,
    retrieval_service: RagRetrievalService | None = None,
) -> list[str]:
    """Register only tools whose backing backend service/port is provided."""
    registered: list[str] = []

    if product_tools is not None:
        async def _get_product(
            inp: BaseModel, ctx: ToolExecutionContext
        ) -> BaseModel:
            del ctx
            req = _ProductLookupIn.model_validate(inp)
            p = await product_tools.get_product_details(req.product_id)
            return _ProductLookupOut(
                id=p.id,
                name=p.name,
                sku=p.sku,
                base_price=str(p.base_price),
                sale_price=str(p.sale_price) if p.sale_price is not None else None,
                currency=p.currency,
            )

        async def _get_inventory(
            inp: BaseModel, ctx: ToolExecutionContext
        ) -> BaseModel:
            del ctx
            req = _ProductLookupIn.model_validate(inp)
            avail = await product_tools.get_product_availability(req.product_id)
            return _InventoryLookupOut(
                product_id=avail.product_id,
                product_name=avail.product_name,
                available=avail.available,
                available_quantity=avail.available_quantity,
                status=avail.status,
            )

        registry.register(
            ToolDefinition(
                name="product.get_details",
                description="Retrieve verified active catalog product details and pricing.",
                category="product",
                input_schema=_ProductLookupIn,
                output_schema=_ProductLookupOut,
                allowed_agents=("product-agent", "shopping-agent"),
                read_only=True,
                risk_level="read_only",
                handler=_get_product,
            )
        )
        registry.register(
            ToolDefinition(
                name="inventory.check_availability",
                description="Check authoritative live stock availability for a product.",
                category="inventory",
                input_schema=_ProductLookupIn,
                output_schema=_InventoryLookupOut,
                allowed_agents=("product-agent", "shopping-agent"),
                read_only=True,
                risk_level="read_only",
                handler=_get_inventory,
            )
        )
        registered.extend(["product.get_details", "inventory.check_availability"])

    if order_tools is not None:
        async def _get_order(inp: BaseModel, ctx: ToolExecutionContext) -> BaseModel:
            uid = _require_user_uuid(ctx)
            req = _OrderLookupIn.model_validate(inp)
            order = await order_tools.get_order_by_reference(
                order_reference=req.order_number,
                user_id=uid,
            )
            return _OrderLookupOut(
                id=order.id,
                order_number=order.order_number,
                status=order.status,
                payment_status=order.payment_status,
                total_amount=str(order.total_amount),
                currency=order.currency,
            )

        registry.register(
            ToolDefinition(
                name="order.get_status",
                description="Retrieve customer-owned order status and payment summary.",
                category="order",
                input_schema=_OrderLookupIn,
                output_schema=_OrderLookupOut,
                allowed_agents=("order-agent",),
                read_only=True,
                risk_level="read_only",
                handler=_get_order,
            )
        )
        registered.append("order.get_status")

    if return_tools is not None:
        async def _check_return(inp: BaseModel, ctx: ToolExecutionContext) -> BaseModel:
            uid = _require_user_uuid(ctx)
            req = _ReturnEligibilityIn.model_validate(inp)
            res = await return_tools.check_return_eligibility(
                order_reference=req.order_number,
                user_id=uid,
            )
            return _ReturnEligibilityOut(
                eligible=res.eligible,
                order_number=res.order_number,
                reasons=res.reasons,
                next_steps=res.next_steps,
            )

        registry.register(
            ToolDefinition(
                name="return.check_eligibility",
                description="Check authoritative return eligibility for a customer order.",
                category="return",
                input_schema=_ReturnEligibilityIn,
                output_schema=_ReturnEligibilityOut,
                allowed_agents=("return-agent",),
                read_only=True,
                risk_level="read_only",
                handler=_check_return,
            )
        )
        registered.append("return.check_eligibility")

    if refund_tools is not None:
        async def _check_refund(inp: BaseModel, ctx: ToolExecutionContext) -> BaseModel:
            uid = _require_user_uuid(ctx)
            req = _ReturnEligibilityIn.model_validate(inp)
            res = await refund_tools.check_refund_eligibility(
                order_reference=req.order_number,
                user_id=uid,
            )
            return _RefundEligibilityOut(
                eligible=res.eligible,
                order_number=res.order_number,
                refundable_amount=str(res.refundable_amount),
                currency=res.currency,
                requires_human_approval=res.requires_human_approval,
                next_steps=res.next_steps,
            )

        registry.register(
            ToolDefinition(
                name="refund.check_eligibility",
                description="Check backend-calculated refund eligibility for an order.",
                category="refund",
                input_schema=_ReturnEligibilityIn,
                output_schema=_RefundEligibilityOut,
                allowed_agents=("refund-agent",),
                read_only=True,
                risk_level="read_only",
                handler=_check_refund,
            )
        )
        registered.append("refund.check_eligibility")

    if support_tools is not None:
        async def _create_ticket(inp: BaseModel, ctx: ToolExecutionContext) -> BaseModel:
            uid = _require_user_uuid(ctx)
            req = _SupportTicketCreateIn.model_validate(inp)
            tkt = await support_tools.create_support_ticket(
                user_id=uid,
                category=req.category,
                subject=req.subject,
                description=req.description,
                order_reference=req.order_reference,
                idempotency_key=ctx.idempotency_key,
            )
            return _SupportTicketOut(
                ticket_id=tkt.ticket_id,
                status=tkt.status,
                subject=tkt.subject,
            )

        registry.register(
            ToolDefinition(
                name="support.create_ticket",
                description="Create a customer support ticket via authorized support service.",
                category="support",
                input_schema=_SupportTicketCreateIn,
                output_schema=_SupportTicketOut,
                allowed_agents=("support-agent",),
                read_only=False,
                risk_level="reversible_write",
                idempotent=True,
                handler=_create_ticket,
            )
        )
        registered.append("support.create_ticket")

    if retrieval_service is not None:
        async def _search_rag(inp: BaseModel, ctx: ToolExecutionContext) -> BaseModel:
            del ctx
            req = _KnowledgeSearchIn.model_validate(inp)
            res = await retrieval_service.retrieve(
                query=req.query,
                filters=RetrievalFilter(
                    product_id=req.product_id,
                    access_scope=KnowledgeAccessScope.PUBLIC,
                    published_only=True,
                ),
                strategy="hybrid",
                top_k=req.top_k,
            )
            return _KnowledgeSearchOut(
                evidence_count=len(res.evidence),
                source_references=res.source_references,
                insufficient_evidence=res.insufficient_evidence,
            )

        registry.register(
            ToolDefinition(
                name="knowledge.search_public",
                description="Search approved public RAG knowledge documents.",
                category="knowledge",
                input_schema=_KnowledgeSearchIn,
                output_schema=_KnowledgeSearchOut,
                allowed_agents=(
                    "product-agent",
                    "support-agent",
                    "shopping-agent",
                    "return-agent",
                    "refund-agent",
                ),
                read_only=True,
                risk_level="read_only",
                handler=_search_rag,
            )
        )
        registered.append("knowledge.search_public")

    return registered


__all__ = ["Any", "register_default_ecommerce_tools"]
