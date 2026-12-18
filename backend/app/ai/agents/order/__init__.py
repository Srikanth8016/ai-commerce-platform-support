"""Order Agent package and Supervisor registration helper."""

from __future__ import annotations

from app.ai.agents.base import SpecializedAgentHandlerRegistry
from app.ai.agents.order.agent import OrderAgent
from app.ai.agents.order.tools import OrderToolsPort
from app.ai.agents.registry import AgentDefinition, AgentRegistry


def register_order_agent(
    *,
    registry: AgentRegistry,
    handlers: SpecializedAgentHandlerRegistry,
    tools: OrderToolsPort,
) -> OrderAgent:
    """Register an operational OrderAgent in AgentRegistry and handlers."""
    agent = OrderAgent(tools=tools)
    handlers.register(agent)
    registry.register(
        AgentDefinition(
            agent_id="order-agent",
            name="Order Agent",
            agent_type="Order & Fulfilment Support",
            description=(
                "Authenticated order status lookup, shipment tracking, and "
                "payment status inquiries."
            ),
            capabilities=[
                "Order Lookup",
                "Shipment Tracking",
                "Payment Status",
                "Cancellation Guidance",
            ],
            registered_tools=[
                "get_customer_orders",
                "get_order_by_reference",
                "get_shipment_details",
                "get_tracking_information",
                "get_payment_status",
            ],
            status="ready",
            operational=True,
            version="1.0.0",
        )
    )
    return agent


__all__ = ["OrderAgent", "register_order_agent"]
