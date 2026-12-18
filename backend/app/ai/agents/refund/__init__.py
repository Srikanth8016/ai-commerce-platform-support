"""Refund Agent package and Supervisor registration helper."""

from __future__ import annotations

from app.ai.agents.base import SpecializedAgentHandlerRegistry
from app.ai.agents.refund.agent import RefundAgent
from app.ai.agents.refund.tools import RefundToolsPort
from app.ai.agents.registry import AgentDefinition, AgentRegistry


def register_refund_agent(
    *,
    registry: AgentRegistry,
    handlers: SpecializedAgentHandlerRegistry,
    tools: RefundToolsPort,
) -> RefundAgent:
    """Register an operational RefundAgent in AgentRegistry and handlers."""
    agent = RefundAgent(tools=tools)
    handlers.register(agent)
    registry.register(
        AgentDefinition(
            agent_id="refund-agent",
            name="Refund Agent",
            agent_type="Financial Refund Support",
            description=(
                "Refund policy lookup, backend-calculated eligibility checks, "
                "HITL approval requests, and refund status tracking."
            ),
            capabilities=[
                "Refund Policy",
                "Refund Eligibility",
                "Approval Workflow",
                "Refund Tracking",
            ],
            registered_tools=[
                "get_refund_policy",
                "check_refund_eligibility",
                "create_refund_approval_request",
                "get_customer_refunds",
                "get_refund_by_reference",
            ],
            status="ready",
            operational=True,
            version="1.0.0",
        )
    )
    return agent


__all__ = ["RefundAgent", "register_refund_agent"]
