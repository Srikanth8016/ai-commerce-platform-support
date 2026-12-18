"""Centralized, extensible AI agent registry."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

AgentOperationalStatus = Literal["planned", "ready", "disabled"]


class AgentDefinition(BaseModel):
    """Metadata describing a registered AI agent and its operational readiness."""

    agent_id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=120)
    agent_type: str = Field(min_length=1, max_length=120)
    description: str
    capabilities: list[str] = Field(default_factory=list)
    registered_tools: list[str] = Field(default_factory=list)
    status: AgentOperationalStatus = "planned"
    operational: bool = False
    version: str = "0.1.0"
    configuration: dict[str, Any] = Field(default_factory=dict)


class AgentRegistry:
    """Extensible registry of planned and operational AI agents."""

    def __init__(self, agents: list[AgentDefinition] | None = None) -> None:
        self._agents: dict[str, AgentDefinition] = {}
        for agent in agents if agents is not None else _default_planned_agents():
            self.register(agent)

    def register(self, definition: AgentDefinition) -> None:
        """Register or replace an agent definition."""
        self._agents[definition.agent_id] = definition

    def list_agents(self) -> list[AgentDefinition]:
        """Return all registered agent definitions in deterministic order."""
        return list(self._agents.values())

    def get_agent(self, agent_id: str) -> AgentDefinition | None:
        """Look up a single agent definition by identifier."""
        return self._agents.get(agent_id)

    def is_operational(self, agent_id: str) -> bool:
        """Return True only if the agent exists and is marked operational."""
        agent = self._agents.get(agent_id)
        return bool(agent is not None and agent.operational and agent.status == "ready")


def _default_planned_agents() -> list[AgentDefinition]:
    return [
        AgentDefinition(
            agent_id="shopping-agent",
            name="Shopping Agent",
            agent_type="Discovery & Recommendations",
            description=(
                "Natural-language product discovery, catalog comparison, and cart guidance."
            ),
            capabilities=["Catalog Search", "Product Comparison", "Cart Assistance"],
        ),
        AgentDefinition(
            agent_id="order-agent",
            name="Order Agent",
            agent_type="Order & Fulfilment Support",
            description="Authenticated order status lookup and shipment tracking explanations.",
            capabilities=["Order Lookup", "Shipment Tracking", "Cancellation Guidance"],
        ),
        AgentDefinition(
            agent_id="support-agent",
            name="Support Agent",
            agent_type="Customer Support Triage",
            description="Policy Q&A, issue triage, and escalation handoff to human supervisors.",
            capabilities=["Policy Q&A", "Ticket Triage", "Human Escalation"],
        ),
        AgentDefinition(
            agent_id="return-agent",
            name="Return Agent",
            agent_type="Returns & Eligibility",
            description="Return eligibility verification and return-request guidance.",
            capabilities=["Return Eligibility", "Return Status", "Policy Enforcement"],
        ),
        AgentDefinition(
            agent_id="refund-agent",
            name="Refund Agent",
            agent_type="Financial Refund Support",
            description=(
                "Read-only refund reporting with human-in-the-loop approval "
                "for financial actions."
            ),
            capabilities=["Refund Status", "Settlement Lookup", "Approval Required"],
        ),
        AgentDefinition(
            agent_id="product-agent",
            name="Product Agent",
            agent_type="Catalog & Specifications",
            description="Product specification Q&A and stock availability lookup.",
            capabilities=["Specifications Q&A", "Variant Lookup", "Stock Check"],
        ),
        AgentDefinition(
            agent_id="supervisor-agent",
            name="Supervisor Agent",
            agent_type="LangGraph Orchestrator",
            description=(
                "Routes customer intents across specialized agents and enforces guardrails."
            ),
            capabilities=["Intent Routing", "Guardrail Enforcement", "Handoff Control"],
        ),
    ]


default_agent_registry = AgentRegistry()
