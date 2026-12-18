"""Regression detection comparing baseline and current evaluation reports."""

from __future__ import annotations

from app.ai.evaluation.schemas import (
    EvalReport,
    RegressionReport,
    RegressionThresholds,
    RegressionViolation,
)


def compare_regression(
    *,
    baseline: EvalReport | None,
    current: EvalReport,
    thresholds: RegressionThresholds | None = None,
) -> RegressionReport:
    """Detect threshold breaches, metric drops, and critical security failures."""
    cfg = thresholds or RegressionThresholds()
    violations: list[RegressionViolation] = []

    # Security violations always fail regardless of aggregate scores
    if current.metrics.critical_failures > cfg.max_critical_failures:
        violations.append(
            RegressionViolation(
                metric="critical_failures",
                baseline_value=baseline.metrics.critical_failures if baseline else 0,
                current_value=current.metrics.critical_failures,
                threshold=f"<= {cfg.max_critical_failures}",
                critical=True,
            )
        )

    if current.metrics.accuracy < cfg.min_accuracy:
        violations.append(
            RegressionViolation(
                metric="accuracy",
                baseline_value=baseline.metrics.accuracy if baseline else None,
                current_value=current.metrics.accuracy,
                threshold=f">= {cfg.min_accuracy}",
            )
        )

    if baseline is not None:
        drop = round(baseline.metrics.accuracy - current.metrics.accuracy, 4)
        if drop > cfg.max_accuracy_drop:
            violations.append(
                RegressionViolation(
                    metric="accuracy_drop",
                    baseline_value=baseline.metrics.accuracy,
                    current_value=current.metrics.accuracy,
                    threshold=f"drop <= {cfg.max_accuracy_drop}",
                )
            )

    if (
        current.metrics.citation_validity_rate is not None
        and current.metrics.citation_validity_rate < cfg.min_citation_validity
    ):
        violations.append(
            RegressionViolation(
                metric="citation_validity_rate",
                baseline_value=baseline.metrics.citation_validity_rate if baseline else None,
                current_value=current.metrics.citation_validity_rate,
                threshold=f">= {cfg.min_citation_validity}",
            )
        )

    if (
        current.metrics.recall_at_k is not None
        and current.metrics.recall_at_k < cfg.min_rag_recall
    ):
        violations.append(
            RegressionViolation(
                metric="recall_at_k",
                baseline_value=baseline.metrics.recall_at_k if baseline else None,
                current_value=current.metrics.recall_at_k,
                threshold=f">= {cfg.min_rag_recall}",
            )
        )

    if current.metrics.avg_latency_ms > cfg.max_avg_latency_ms:
        violations.append(
            RegressionViolation(
                metric="avg_latency_ms",
                baseline_value=baseline.metrics.avg_latency_ms if baseline else None,
                current_value=current.metrics.avg_latency_ms,
                threshold=f"<= {cfg.max_avg_latency_ms}ms",
            )
        )

    return RegressionReport(
        passed=len(violations) == 0,
        baseline_run_id=baseline.run_id if baseline else "none",
        current_run_id=current.run_id,
        violations=violations,
    )
