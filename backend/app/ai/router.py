"""Foundational Admin AI endpoints for health, agent registry, and readiness."""

from __future__ import annotations

import importlib.util
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel, Field

from app.ai.agents.registry import AgentDefinition, AgentRegistry, default_agent_registry
from app.ai.graphs.routing_graph import RoutingGraphOrchestrator
from app.ai.graphs.supervisor_graph import SupervisorOrchestrator
from app.ai.llm.groq_client import GroqHealthStatus, GroqLLMService
from app.ai.orchestration.supervisor_state import SupervisorOrchestrationResponse
from app.ai.routing.intent_service import IntentDetectionService
from app.ai.routing.router_service import AgentRouterService, RoutingDecision
from app.core.config import Settings
from app.core.exceptions import NotFoundError
from app.modules.auth.dependencies import get_request_settings, require_roles
from app.modules.users.models import User

admin_ai_router = APIRouter(prefix="/admin/ai", tags=["Admin AI Foundation"])


class AiFoundationHealthResponse(BaseModel):
    """Safe AI infrastructure health & readiness summary."""

    groq: GroqHealthStatus
    langgraph_installed: bool
    langchain_groq_installed: bool
    operational_agents: int
    total_registered_agents: int


class AgentReadinessResponse(BaseModel):
    """Operational readiness check for a registered agent."""

    agent_id: str
    status: str
    operational: bool
    reason: str


class RoutingAnalyzeRequest(BaseModel):
    """Request payload for protected intent & routing analysis."""

    conversation_id: str = Field(min_length=1, max_length=64)
    message: str = Field(min_length=1, max_length=2000)


def get_agent_registry() -> AgentRegistry:
    """Dependency providing the centralized AgentRegistry."""
    return default_agent_registry


@admin_ai_router.get(
    "/health",
    response_model=AiFoundationHealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Inspect AI provider and orchestration foundation health",
)
async def get_admin_ai_health(
    request: Request,
    _current_user: Annotated[User, Depends(require_roles("admin", "support_agent"))],
    settings: Annotated[Settings, Depends(get_request_settings)],
    registry: Annotated[AgentRegistry, Depends(get_agent_registry)],
) -> AiFoundationHealthResponse:
    """Return credential-free Groq configuration and orchestration readiness."""
    llm_service = getattr(request.app.state, "groq_service", None)
    if not isinstance(llm_service, GroqLLMService):
        llm_service = GroqLLMService(settings=settings)
    agents = registry.list_agents()
    return AiFoundationHealthResponse(
        groq=await llm_service.health_check(probe=False),
        langgraph_installed=importlib.util.find_spec("langgraph") is not None,
        langchain_groq_installed=importlib.util.find_spec("langchain_groq") is not None,
        operational_agents=sum(1 for a in agents if a.operational),
        total_registered_agents=len(agents),
    )


@admin_ai_router.get(
    "/agents",
    response_model=list[AgentDefinition],
    status_code=status.HTTP_200_OK,
    summary="List registered AI agents",
)
async def list_registered_agents(
    _current_user: Annotated[User, Depends(require_roles("admin", "support_agent"))],
    registry: Annotated[AgentRegistry, Depends(get_agent_registry)],
) -> list[AgentDefinition]:
    """Return all registered agent definitions and their operational statuses."""
    return registry.list_agents()


@admin_ai_router.get(
    "/agents/{agent_id}",
    response_model=AgentDefinition,
    status_code=status.HTTP_200_OK,
    summary="Get registered AI agent details",
)
async def get_registered_agent(
    agent_id: str,
    _current_user: Annotated[User, Depends(require_roles("admin", "support_agent"))],
    registry: Annotated[AgentRegistry, Depends(get_agent_registry)],
) -> AgentDefinition:
    """Return a single registered agent definition or 404."""
    agent = registry.get_agent(agent_id)
    if agent is None:
        raise NotFoundError(f"Agent '{agent_id}' is not registered.")
    return agent


@admin_ai_router.get(
    "/agents/{agent_id}/readiness",
    response_model=AgentReadinessResponse,
    status_code=status.HTTP_200_OK,
    summary="Check whether a registered AI agent is operational",
)
async def get_agent_readiness(
    agent_id: str,
    _current_user: Annotated[User, Depends(require_roles("admin", "support_agent"))],
    registry: Annotated[AgentRegistry, Depends(get_agent_registry)],
) -> AgentReadinessResponse:
    """Report operational readiness without executing unimplemented agent graphs."""
    agent = registry.get_agent(agent_id)
    if agent is None:
        raise NotFoundError(f"Agent '{agent_id}' is not registered.")
    is_ready = registry.is_operational(agent_id)
    return AgentReadinessResponse(
        agent_id=agent.agent_id,
        status=agent.status,
        operational=is_ready,
        reason=(
            "Agent is operational."
            if is_ready
            else (
                f"Agent '{agent.agent_id}' is '{agent.status}' "
                "and awaiting domain graph implementation."
            )
        ),
    )


@admin_ai_router.post(
    "/routing/analyze",
    response_model=RoutingDecision,
    status_code=status.HTTP_200_OK,
    summary="Analyze customer message intent, entities, and target agent routing",
)
async def analyze_routing(
    payload: RoutingAnalyzeRequest,
    request: Request,
    current_user: Annotated[User, Depends(require_roles("admin", "support_agent"))],
    settings: Annotated[Settings, Depends(get_request_settings)],
    registry: Annotated[AgentRegistry, Depends(get_agent_registry)],
) -> RoutingDecision:
    """Run intent detection and routing policy without executing business actions."""
    llm_service = getattr(request.app.state, "groq_service", None)
    if not isinstance(llm_service, GroqLLMService):
        llm_service = GroqLLMService(settings=settings)
    active_llm = llm_service if llm_service.is_configured() else None
    orchestrator = RoutingGraphOrchestrator(
        intent_service=IntentDetectionService(llm_service=active_llm),
        router_service=AgentRouterService(registry=registry),
    )
    correlation_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    return await orchestrator.run(
        conversation_id=payload.conversation_id,
        correlation_id=correlation_id,
        user_message=payload.message,
        caller_permissions=list(current_user.permission_names),
    )


@admin_ai_router.post(
    "/orchestrate",
    response_model=SupervisorOrchestrationResponse,
    status_code=status.HTTP_200_OK,
    summary="Run Supervisor multi-agent orchestration for an authorized operator",
)
async def orchestrate_supervisor(
    payload: RoutingAnalyzeRequest,
    request: Request,
    current_user: Annotated[User, Depends(require_roles("admin", "support_agent"))],
    settings: Annotated[Settings, Depends(get_request_settings)],
    registry: Annotated[AgentRegistry, Depends(get_agent_registry)],
) -> SupervisorOrchestrationResponse:
    """Coordinate routing and specialized agent execution via SupervisorOrchestrator."""
    llm_service = getattr(request.app.state, "groq_service", None)
    if not isinstance(llm_service, GroqLLMService):
        llm_service = GroqLLMService(settings=settings)
    active_llm = llm_service if llm_service.is_configured() else None
    routing_graph = RoutingGraphOrchestrator(
        intent_service=IntentDetectionService(llm_service=active_llm),
        router_service=AgentRouterService(registry=registry),
    )
    supervisor = SupervisorOrchestrator(
        registry=registry,
        routing_graph=routing_graph,
    )
    correlation_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    return await supervisor.run(
        conversation_id=payload.conversation_id,
        user_id=str(current_user.id),
        user_message=payload.message,
        correlation_id=correlation_id,
        caller_permissions=list(current_user.permission_names),
    )
