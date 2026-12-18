"""Return Agent package and Supervisor registration helper."""

from __future__ import annotations

from app.ai.agents.base import SpecializedAgentHandlerRegistry
from app.ai.agents.registry import AgentDefinition, AgentRegistry
from app.ai.agents.returns.agent import ReturnAgent
from app.ai.agents.returns.tools import ReturnToolsPort


def register_return_agent(
    *,
    registry: AgentRegistry,
    handlers: SpecializedAgentHandlerRegistry,
    tools: ReturnToolsPort,
) -> ReturnAgent:
    """Register an operational ReturnAgent in AgentRegistry and handlers."""
    agent = ReturnAgent(tools=tools)
    handlers.register(agent)
    registry.register(
        AgentDefinition(
            agent_id="return-agent",
            name="Return Agent",
            agent_type="Returns & Eligibility",
            description=(
                "Return policy lookup, eligibility verification, return request "
                "submission, and return status tracking."
            ),
            capabilities=[
                "Return Policy",
                "Return Eligibility",
                "Return Submission",
                "Return Tracking",
            ],
            registered_tools=[
                "get_return_policy",
                "check_return_eligibility",
                "submit_return_request",
                "get_customer_returns",
                "get_return_by_reference",
            ],
            status="ready",
            operational=True,
            version="1.0.0",
        )
    )
    return agent


__all__ = ["ReturnAgent", "register_return_agent"]
