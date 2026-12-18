"""Bounded-cardinality Prometheus metrics for AI, LLM, RAG, Tools, and Eval."""

from __future__ import annotations

from prometheus_client import REGISTRY, CollectorRegistry, Counter, Histogram


class AIMetrics:
    """Prometheus metric collectors enforcing strictly bounded label cardinality."""

    def __init__(self, registry: CollectorRegistry = REGISTRY) -> None:
        self.registry = registry

        # Agent metrics (bounded: agent_id, outcome, reason_category)
        self.agent_executions = Counter(
            "ai_agent_executions_total",
            "Total AI agent executions",
            ["agent_id", "outcome"],
            registry=registry,
        )
        self.agent_duration = Histogram(
            "ai_agent_execution_duration_seconds",
            "AI agent execution duration in seconds",
            ["agent_id"],
            registry=registry,
        )
        self.agent_handoffs = Counter(
            "ai_agent_handoffs_total",
            "Total AI agent-to-agent handoffs",
            ["from_agent", "to_agent"],
            registry=registry,
        )
        self.agent_escalations = Counter(
            "ai_agent_escalations_total",
            "Total AI escalations to human support",
            ["agent_id", "reason_category"],
            registry=registry,
        )

        # Groq LLM metrics (bounded: model, outcome, token_type)
        self.llm_requests = Counter(
            "ai_llm_requests_total",
            "Total Groq LLM requests",
            ["model", "outcome"],
            registry=registry,
        )
        self.llm_duration = Histogram(
            "ai_llm_request_duration_seconds",
            "Groq LLM request latency in seconds",
            ["model"],
            registry=registry,
        )
        self.llm_tokens = Counter(
            "ai_llm_tokens_total",
            "Total Groq LLM tokens recorded",
            ["model", "token_type"],
            registry=registry,
        )
        self.llm_retries = Counter(
            "ai_llm_retries_total",
            "Total Groq LLM retries",
            ["model"],
            registry=registry,
        )
        self.llm_rate_limits = Counter(
            "ai_llm_rate_limits_total",
            "Total Groq rate-limit errors",
            ["model"],
            registry=registry,
        )

        # RAG metrics (bounded: strategy, cache_hit, empty)
        self.rag_retrievals = Counter(
            "ai_rag_retrievals_total",
            "Total RAG retrieval executions",
            ["strategy", "cache_hit", "empty"],
            registry=registry,
        )
        self.rag_duration = Histogram(
            "ai_rag_retrieval_duration_seconds",
            "RAG retrieval duration in seconds",
            ["strategy"],
            registry=registry,
        )
        self.rag_citation_failures = Counter(
            "ai_rag_citation_failures_total",
            "Total fabricated or invalid RAG citation rejections",
            registry=registry,
        )

        # Tool & MCP metrics (bounded: tool_name, status)
        self.tool_executions = Counter(
            "ai_tool_executions_total",
            "Total AI tool executions",
            ["tool_name", "status"],
            registry=registry,
        )
        self.tool_duration = Histogram(
            "ai_tool_duration_seconds",
            "AI tool execution duration in seconds",
            ["tool_name"],
            registry=registry,
        )
        self.tool_permission_denials = Counter(
            "ai_tool_permission_denials_total",
            "Total unauthorized tool execution attempts",
            ["tool_name"],
            registry=registry,
        )
        self.tool_approvals_required = Counter(
            "ai_tool_approvals_required_total",
            "Total tool calls paused for human approval",
            ["tool_name"],
            registry=registry,
        )

        # Evaluation metrics
        self.eval_runs = Counter(
            "ai_eval_runs_total",
            "Total AI evaluation runs",
            ["dataset", "passed"],
            registry=registry,
        )
        self.eval_critical_failures = Counter(
            "ai_eval_critical_failures_total",
            "Total critical security failures detected in evaluation",
            ["dataset"],
            registry=registry,
        )
