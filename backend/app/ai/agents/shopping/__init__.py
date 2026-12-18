"""Shopping Agent package and Supervisor registration helper."""

from __future__ import annotations

from app.ai.agents.base import SpecializedAgentHandlerRegistry
from app.ai.agents.registry import AgentDefinition, AgentRegistry
from app.ai.agents.shopping.agent import ShoppingAgent
from app.ai.agents.shopping.tools import ShoppingToolsPort
from app.ai.llm.groq_client import GroqLLMService


def register_shopping_agent(
    *,
    registry: AgentRegistry,
    handlers: SpecializedAgentHandlerRegistry,
    tools: ShoppingToolsPort,
    llm_service: GroqLLMService | None = None,
) -> ShoppingAgent:
    """Register an operational ShoppingAgent in both AgentRegistry and handlers."""
    agent = ShoppingAgent(tools=tools, llm_service=llm_service)
    handlers.register(agent)
    registry.register(
        AgentDefinition(
            agent_id="shopping-agent",
            name="Shopping Agent",
            agent_type="Discovery & Recommendations",
            description=(
                "Natural-language product discovery, catalog comparison, and "
                "verified recommendations."
            ),
            capabilities=[
                "Catalog Search",
                "Product Recommendations",
                "Product Comparison",
                "Availability Lookup",
            ],
            registered_tools=[
                "search_products",
                "get_product_details",
                "get_product_categories",
                "get_product_availability",
                "compare_products",
            ],
            status="ready",
            operational=True,
            version="1.0.0",
        )
    )
    return agent


__all__ = ["ShoppingAgent", "register_shopping_agent"]
