"""Product Knowledge Agent package and Supervisor registration helper."""

from __future__ import annotations

from app.ai.agents.base import SpecializedAgentHandlerRegistry
from app.ai.agents.product.agent import ProductAgent
from app.ai.agents.product.tools import ProductToolsPort
from app.ai.agents.registry import AgentDefinition, AgentRegistry


def register_product_agent(
    *,
    registry: AgentRegistry,
    handlers: SpecializedAgentHandlerRegistry,
    tools: ProductToolsPort,
) -> ProductAgent:
    """Register an operational ProductAgent in AgentRegistry and handlers."""
    agent = ProductAgent(tools=tools)
    handlers.register(agent)
    registry.register(
        AgentDefinition(
            agent_id="product-agent",
            name="Product Agent",
            agent_type="Catalog & Specifications",
            description=(
                "Product knowledge Q&A, technical specifications, comparisons, "
                "live pricing/inventory lookup, approved reviews, and RAG FAQs."
            ),
            capabilities=[
                "Specifications Q&A",
                "Product Comparison",
                "Price & Stock Check",
                "Reviews & RAG FAQs",
            ],
            registered_tools=[
                "search_products",
                "get_product_details",
                "compare_products",
                "get_product_availability",
                "get_product_reviews",
                "search_knowledge",
            ],
            status="ready",
            operational=True,
            version="1.0.0",
        )
    )
    return agent


__all__ = ["ProductAgent", "register_product_agent"]
