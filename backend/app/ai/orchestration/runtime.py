"""Unified production dependency factory wiring all AI agents, RAG, memory, and HITL."""

from __future__ import annotations

import importlib.util
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.agents.base import SpecializedAgentHandlerRegistry
from app.ai.agents.order import register_order_agent
from app.ai.agents.order.tools import BackendOrderTools
from app.ai.agents.product import register_product_agent
from app.ai.agents.product.knowledge import KnowledgeRetrieverPort, NullKnowledgeRetriever
from app.ai.agents.product.tools import BackendProductTools
from app.ai.agents.refund import register_refund_agent
from app.ai.agents.refund.tools import BackendRefundTools
from app.ai.agents.registry import AgentRegistry
from app.ai.agents.returns import register_return_agent
from app.ai.agents.returns.tools import BackendReturnTools
from app.ai.agents.shopping import register_shopping_agent
from app.ai.agents.shopping.tools import BackendShoppingTools
from app.ai.agents.support import register_support_agent
from app.ai.agents.support.tools import BackendSupportTools
from app.ai.approvals.service import HITLApprovalService
from app.ai.embeddings.service import (
    EmbeddingService,
    SentenceTransformerEmbeddingProvider,
)
from app.ai.graphs.supervisor_graph import SupervisorOrchestrator
from app.ai.guardrails.service import GuardrailService
from app.ai.llm.groq_client import GroqLLMService
from app.ai.memory.repository import MemoryRepository
from app.ai.memory.service import MemoryService
from app.ai.rag.cache import RetrievalCache
from app.ai.rag.grounding import GroundedAnswerService
from app.ai.rag.repository import KnowledgeRepository
from app.ai.rag.retrieval import RagRetrievalKnowledgeAdapter, RagRetrievalService
from app.ai.tools import (
    CentralToolRegistry,
    ToolExecutionEngine,
    register_default_ecommerce_tools,
)
from app.core.config import Settings
from app.modules.categories.service import CategoryService
from app.modules.inventory.services import InventoryService
from app.modules.orders.service import OrderService
from app.modules.payments.providers import get_payment_provider
from app.modules.payments.repository import PaymentRepository
from app.modules.payments.service import PaymentService
from app.modules.products.service import ProductService
from app.modules.refunds.repository import RefundRepository
from app.modules.returns.repository import ReturnRepository
from app.modules.returns.service import ReturnService
from app.modules.reviews.service import ReviewService
from app.modules.shipping.providers import get_shipping_provider
from app.modules.shipping.repository import ShippingRepository
from app.modules.shipping.service import ShippingService
from app.modules.support.service import SupportService


def _build_optional_rag(
    *,
    session: AsyncSession,
    redis_client: Any | None,
) -> tuple[RagRetrievalService | None, KnowledgeRetrieverPort]:
    if importlib.util.find_spec("sentence_transformers") is None:
        return None, NullKnowledgeRetriever()
    embeddings = EmbeddingService(SentenceTransformerEmbeddingProvider())
    retrieval = RagRetrievalService(
        repository=KnowledgeRepository(session),
        embeddings=embeddings,
        cache=RetrievalCache(redis_client=redis_client),
    )
    return retrieval, RagRetrievalKnowledgeAdapter(retrieval)


def build_supervisor_orchestrator(
    *,
    session: AsyncSession,
    settings: Settings,
    redis_client: Any | None = None,
    groq_service: GroqLLMService | None = None,
) -> SupervisorOrchestrator:
    """Build a fully wired SupervisorOrchestrator bound to the request DB session."""
    llm = groq_service or GroqLLMService(settings=settings)
    registry = AgentRegistry()
    handlers = SpecializedAgentHandlerRegistry()

    product_svc = ProductService(session=session)
    category_svc = CategoryService(session=session)
    inventory_svc = InventoryService(session=session)
    review_svc = ReviewService(session=session)
    order_svc = OrderService(session=session)
    payment_svc = PaymentService(session=session, provider=get_payment_provider())
    shipping_svc = ShippingService(session=session, provider=get_shipping_provider())
    return_svc = ReturnService(session=session)
    support_svc = SupportService(session=session)

    retrieval_svc, knowledge_port = _build_optional_rag(
        session=session, redis_client=redis_client
    )
    grounded_svc = GroundedAnswerService(llm_service=llm)

    shopping_tools = BackendShoppingTools(
        product_service=product_svc,
        category_service=category_svc,
        inventory_service=inventory_svc,
    )
    product_tools = BackendProductTools(
        product_service=product_svc,
        inventory_service=inventory_svc,
        review_service=review_svc,
        knowledge_retriever=knowledge_port,
    )
    order_tools = BackendOrderTools(
        order_service=order_svc,
        shipping_service=shipping_svc,
        payment_service=payment_svc,
    )
    return_tools = BackendReturnTools(
        return_service=return_svc,
        order_service=order_svc,
        return_repo=ReturnRepository(session),
        shipping_repo=ShippingRepository(session),
    )
    refund_tools = BackendRefundTools(
        order_service=order_svc,
        payment_repo=PaymentRepository(session),
        refund_repo=RefundRepository(session),
        return_repo=ReturnRepository(session),
    )
    support_tools = BackendSupportTools(support_service=support_svc)

    register_shopping_agent(
        registry=registry, handlers=handlers, tools=shopping_tools, llm_service=llm
    )
    register_product_agent(registry=registry, handlers=handlers, tools=product_tools)
    register_order_agent(registry=registry, handlers=handlers, tools=order_tools)
    register_return_agent(registry=registry, handlers=handlers, tools=return_tools)
    register_refund_agent(registry=registry, handlers=handlers, tools=refund_tools)
    register_support_agent(
        registry=registry, handlers=handlers, tools=support_tools
    )

    # Suppress unused warning when grounded_svc is ready for live RAG injection
    _ = (retrieval_svc, grounded_svc)

    memory_svc = MemoryService(
        repository=MemoryRepository(session),
        redis_client=redis_client,
    )
    return SupervisorOrchestrator(
        registry=registry,
        handlers=handlers,
        guardrails=GuardrailService(),
        memory_service=memory_svc,
    )


def build_tool_execution_engine(
    *,
    session: AsyncSession,
    redis_client: Any | None = None,
) -> ToolExecutionEngine:
    """Build CentralToolRegistry + ToolExecutionEngine backed by persistent HITL."""
    tool_reg = CentralToolRegistry()
    order_svc = OrderService(session=session)
    product_svc = ProductService(session=session)
    inventory_svc = InventoryService(session=session)
    review_svc = ReviewService(session=session)
    return_svc = ReturnService(session=session)
    payment_svc = PaymentService(session=session, provider=get_payment_provider())
    shipping_svc = ShippingService(session=session, provider=get_shipping_provider())
    retrieval_svc, knowledge_port = _build_optional_rag(
        session=session, redis_client=redis_client
    )

    register_default_ecommerce_tools(
        registry=tool_reg,
        product_tools=BackendProductTools(
            product_service=product_svc,
            inventory_service=inventory_svc,
            review_service=review_svc,
            knowledge_retriever=knowledge_port,
        ),
        order_tools=BackendOrderTools(
            order_service=order_svc,
            shipping_service=shipping_svc,
            payment_service=payment_svc,
        ),
        return_tools=BackendReturnTools(
            return_service=return_svc,
            order_service=order_svc,
            return_repo=ReturnRepository(session),
            shipping_repo=ShippingRepository(session),
        ),
        refund_tools=BackendRefundTools(
            order_service=order_svc,
            payment_repo=PaymentRepository(session),
            refund_repo=RefundRepository(session),
            return_repo=ReturnRepository(session),
        ),
        retrieval_service=retrieval_svc,
    )
    return ToolExecutionEngine(
        registry=tool_reg,
        hitl_service=HITLApprovalService(session=session),
    )
