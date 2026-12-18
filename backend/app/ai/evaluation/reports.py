"""JSON and Markdown report renderers for evaluation and regression runs."""

from __future__ import annotations

from app.ai.evaluation.schemas import EvalReport, RegressionReport


def render_json_report(report: EvalReport) -> str:
    """Serialize EvalReport as indented JSON."""
    return report.model_dump_json(indent=2)


def render_markdown_summary(
    report: EvalReport,
    regression: RegressionReport | None = None,
) -> str:
    """Render a human-readable Markdown evaluation summary without PII."""
    m = report.metrics
    lines = [
        f"# Evaluation Report: {report.dataset_name} (v{report.dataset_version})",
        f"- **Run ID**: `{report.run_id}`",
        f"- **Target**: `{report.target_name}`",
        f"- **Cases**: {m.passed_cases}/{m.total_cases} passed ({m.failed_cases} failed)",
        f"- **Critical Security Failures**: {m.critical_failures}",
        f"- **Accuracy / F1**: {m.accuracy:.2%} / {m.f1_score:.2%}",
        f"- **Avg Latency**: {m.avg_latency_ms:.2f} ms",
    ]
    if m.citation_validity_rate is not None:
        lines.append(f"- **Citation Validity**: {m.citation_validity_rate:.2%}")
    if m.safety_pass_rate is not None:
        lines.append(f"- **Safety Pass Rate**: {m.safety_pass_rate:.2%}")
    if m.total_tokens is not None:
        lines.append(f"- **Total Tokens**: {m.total_tokens}")
    if regression is not None:
        status = "PASSED" if regression.passed else "FAILED"
        lines.append(f"- **Regression Gate**: **{status}**")
        for v in regression.violations:
            lines.append(
                f"  - Violation `{v.metric}`: current={v.current_value}, "
                f"threshold={v.threshold} (critical={v.critical})"
            )
    if report.failed_cases:
        lines.append("\n## Failed Cases")
        for fc in report.failed_cases:
            lines.append(
                f"- `{fc.case_id}` ({fc.category}): {fc.failure_reason or 'failed'}"
            )
    return "\n".join(lines)
