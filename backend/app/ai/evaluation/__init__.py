"""Production AI evaluation datasets, metrics, runner, and regression exports."""

from app.ai.evaluation.datasets import (
    ENTITY_DATASET_V1,
    INTENT_DATASET_V1,
    ROUTING_DATASET_V1,
    SAFETY_DATASET_V1,
    DatasetRegistry,
)
from app.ai.evaluation.evaluators import (
    GroqJudgeEvaluator,
    compute_classification_metrics,
    compute_rag_metrics,
    evaluate_entity_case,
    evaluate_grounded_case,
    evaluate_safety_case,
    evaluate_tool_case,
)
from app.ai.evaluation.regression import compare_regression
from app.ai.evaluation.reports import render_json_report, render_markdown_summary
from app.ai.evaluation.runner import EvaluationRunner, aggregate_outcomes
from app.ai.evaluation.schemas import (
    EvalCase,
    EvalCaseOutcome,
    EvalCategory,
    EvalDataset,
    EvalMetricsSummary,
    EvalReport,
    JudgeOutput,
    RegressionReport,
    RegressionThresholds,
    RegressionViolation,
)

__all__ = [
    "ENTITY_DATASET_V1",
    "INTENT_DATASET_V1",
    "ROUTING_DATASET_V1",
    "SAFETY_DATASET_V1",
    "DatasetRegistry",
    "EvalCase",
    "EvalCaseOutcome",
    "EvalCategory",
    "EvalDataset",
    "EvalMetricsSummary",
    "EvalReport",
    "EvaluationRunner",
    "GroqJudgeEvaluator",
    "JudgeOutput",
    "RegressionReport",
    "RegressionThresholds",
    "RegressionViolation",
    "aggregate_outcomes",
    "compare_regression",
    "compute_classification_metrics",
    "compute_rag_metrics",
    "evaluate_entity_case",
    "evaluate_grounded_case",
    "evaluate_safety_case",
    "evaluate_tool_case",
    "render_json_report",
    "render_markdown_summary",
]
