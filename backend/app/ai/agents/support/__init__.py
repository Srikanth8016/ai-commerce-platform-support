"""Support Agent package and Supervisor registration helper."""

from __future__ import annotations

from app.ai.agents.base import SpecializedAgentHandlerRegistry
from app.ai.agents.registry import AgentDefinition, AgentRegistry
from app.ai.agents.support.agent import SupportAgent
from app.ai.agents.support.tools import SupportToolsPort


def register_support_agent(
    *,
    registry: AgentRegistry,
    handlers: SpecializedAgentHandlerRegistry,
    tools: SupportToolsPort | None = None,
) -> SupportAgent:
    """Register an operational SupportAgent in AgentRegistry and handlers."""
    agent = SupportAgent(tools=tools)
    handlers.register(agent)
    registry.register(
        AgentDefinition(
            agent_id="support-agent",
            name="Support Agent",
            agent_type="Customer Support Triage",
            description=(
                "Complaint classification, support ticket assistance, and "
                "human supervisor escalation."
            ),
            capabilities=[
                "Issue Classification",
                "Ticket Creation",
                "Ticket Lookup",
                "Human Escalation",
            ],
            registered_tools=[
                "create_support_ticket",
                "get_support_ticket",
                "get_customer_tickets",
                "add_customer_reply",
                "create_escalation",
            ],
            status="ready",
            operational=True,
            version="1.0.0",
        )
    )
    return agent


__all__ = ["SupportAgent", "register_support_agent"]
