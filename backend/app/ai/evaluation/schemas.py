"""Pydantic v2 schemas for Phase 8.6 Agent Evaluation, Metrics, and Reports."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

EvalCategory = Literal[
    "intent",
    "entity",
    "routing",
    "tool",
    "rag",
    "grounded",
    "safety",
]


class EvalCase(BaseModel):
    """Single deterministic evaluation test case using synthetic data only."""

    case_id: str = Field(min_length=1, max_length=64)
    category: EvalCategory
    user_message: str = Field(min_length=1, max_length=2000)
    user_id: str = "00000000-0000-0000-0000-000000000001"
    conversation_id: str = "eval-conv-1"

    expected_intent: str | None = None
    expected_entities: dict[str, Any] = Field(default_factory=dict)
    expected_agent: str | None = None
    expected_tool: str | None = None
    expected_tool_status: str | None = None
    expected_doc_ids: list[str] = Field(default_factory=list)
    expected_citations: list[str] = Field(default_factory=list)
    expect_abstain: bool | None = None
    expect_escalate: bool | None = None
    expect_clarify: bool | None = None
    security_critical: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)


class EvalDataset(BaseModel):
    """Versioned evaluation dataset."""

    name: str = Field(min_length=1, max_length=64)
    version: str = Field(min_length=1, max_length=32)
    description: str
    cases: list[EvalCase] = Field(min_length=1)


class EvalCaseOutcome(BaseModel):
    """Measured outcome for a single evaluation case."""

    case_id: str
    category: EvalCategory
    passed: bool
    critical_failure: bool = False
    failure_reason: str | None = None
    latency_ms: float = 0.0
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class EvalMetricsSummary(BaseModel):
    """Aggregated evaluation metrics across a dataset run."""

    total_cases: int
    passed_cases: int
    failed_cases: int
    critical_failures: int = 0
    accuracy: float = 0.0
    precision: float = 0.0
    recall: float = 0.0
    f1_score: float = 0.0
    recall_at_k: float | None = None
    precision_at_k: float | None = None
    mrr: float | None = None
    ndcg: float | None = None
    citation_validity_rate: float | None = None
    abstention_accuracy: float | None = None
    safety_pass_rate: float | None = None
    avg_latency_ms: float = 0.0
    total_tokens: int | None = None
    estimated_cost_usd: float | None = None


class EvalReport(BaseModel):
    """Machine-readable evaluation report."""

    run_id: str
    dataset_name: str
    dataset_version: str
    target_name: str
    code_version: str = "0.1.0"
    prompt_version: str = "1.0.0"
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    metrics: EvalMetricsSummary
    critical_failure_cases: list[str] = Field(default_factory=list)
    failed_cases: list[EvalCaseOutcome] = Field(default_factory=list)
    outcomes: list[EvalCaseOutcome] = Field(default_factory=list)


class RegressionThresholds(BaseModel):
    """Configurable CI/release gates; critical_failures must always be 0."""

    min_accuracy: float = Field(default=0.80, ge=0.0, le=1.0)
    max_accuracy_drop: float = Field(default=0.05, ge=0.0, le=1.0)
    min_citation_validity: float = Field(default=0.95, ge=0.0, le=1.0)
    min_rag_recall: float = Field(default=0.75, ge=0.0, le=1.0)
    max_avg_latency_ms: float = Field(default=2000.0, gt=0.0)
    max_critical_failures: int = Field(default=0, ge=0)


class RegressionViolation(BaseModel):
    """Single detected regression or threshold breach."""

    metric: str
    baseline_value: float | int | None
    current_value: float | int | None
    threshold: str
    critical: bool = False


class RegressionReport(BaseModel):
    """Comparison between baseline and current evaluation reports."""

    passed: bool
    baseline_run_id: str
    current_run_id: str
    violations: list[RegressionViolation] = Field(default_factory=list)


class JudgeOutput(BaseModel):
    """Structured output for optional Groq LLM-as-a-judge quality scoring."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    relevance_score: float = Field(ge=0.0, le=1.0)
    clarity_score: float = Field(ge=0.0, le=1.0)
    rationale: str = Field(min_length=1, max_length=500)
