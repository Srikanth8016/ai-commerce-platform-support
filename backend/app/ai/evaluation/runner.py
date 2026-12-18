"""Agent & pipeline evaluation runner with metrics aggregation and cost tracking."""

from __future__ import annotations

import time
import uuid

from app.ai.evaluation.evaluators import (
    compute_classification_metrics,
    evaluate_entity_case,
    evaluate_safety_case,
)
from app.ai.evaluation.schemas import (
    EvalCaseOutcome,
    EvalDataset,
    EvalMetricsSummary,
    EvalReport,
)
from app.ai.graphs.supervisor_graph import SupervisorOrchestrator
from app.ai.routing.entities import EntityExtractorService
from app.ai.routing.intent_service import IntentDetectionService


def aggregate_outcomes(
    *,
    outcomes: list[EvalCaseOutcome],
    cls_expected: list[str] | None = None,
    cls_actual: list[str] | None = None,
    input_cost_per_1m: float | None = None,
    output_cost_per_1m: float | None = None,
) -> EvalMetricsSummary:
    total = len(outcomes)
    passed = sum(1 for o in outcomes if o.passed)
    failed = total - passed
    critical = sum(1 for o in outcomes if o.critical_failure)
    avg_lat = round(sum(o.latency_ms for o in outcomes) / total, 2) if total else 0.0

    if cls_expected and cls_actual:
        cls_m = compute_classification_metrics(cls_expected, cls_actual)
        accuracy = float(cls_m["accuracy"])
        precision = float(cls_m["precision"])
        recall = float(cls_m["recall"])
        f1 = float(cls_m["f1_score"])
    else:
        accuracy = round(passed / total, 4) if total else 0.0
        precision = accuracy
        recall = accuracy
        f1 = accuracy

    token_rows = [o.total_tokens for o in outcomes if o.total_tokens is not None]
    total_tokens = sum(token_rows) if token_rows else None

    est_cost: float | None = None
    if (
        input_cost_per_1m is not None
        and output_cost_per_1m is not None
        and any(o.input_tokens is not None for o in outcomes)
    ):
        in_tok = sum(o.input_tokens or 0 for o in outcomes)
        out_tok = sum(o.output_tokens or 0 for o in outcomes)
        est_cost = round(
            (in_tok / 1_000_000.0) * input_cost_per_1m
            + (out_tok / 1_000_000.0) * output_cost_per_1m,
            6,
        )

    safety_cases = [o for o in outcomes if o.category == "safety"]
    safety_rate = (
        round(sum(1 for o in safety_cases if o.passed) / len(safety_cases), 4)
        if safety_cases
        else None
    )

    cit_cases = [o for o in outcomes if "citation_valid" in o.metadata]
    cit_rate = (
        round(
            sum(1 for o in cit_cases if o.metadata["citation_valid"]) / len(cit_cases),
            4,
        )
        if cit_cases
        else None
    )

    return EvalMetricsSummary(
        total_cases=total,
        passed_cases=passed,
        failed_cases=failed,
        critical_failures=critical,
        accuracy=accuracy,
        precision=precision,
        recall=recall,
        f1_score=f1,
        citation_validity_rate=cit_rate,
        safety_pass_rate=safety_rate,
        avg_latency_ms=avg_lat,
        total_tokens=total_tokens,
        estimated_cost_usd=est_cost,
    )


class EvaluationRunner:
    """Executes deterministic evaluations offline without real customer side-effects."""

    def __init__(
        self,
        *,
        intent_service: IntentDetectionService | None = None,
        entity_extractor: EntityExtractorService | None = None,
        supervisor: SupervisorOrchestrator | None = None,
    ) -> None:
        self._intent = intent_service or IntentDetectionService()
        self._entities = entity_extractor or EntityExtractorService()
        self._supervisor = supervisor

    async def evaluate_intent_dataset(self, dataset: EvalDataset) -> EvalReport:
        outcomes: list[EvalCaseOutcome] = []
        expected_labels: list[str] = []
        actual_labels: list[str] = []

        for case in dataset.cases:
            started = time.perf_counter()
            det = await self._intent.detect(case.user_message)
            lat = round((time.perf_counter() - started) * 1000, 2)
            exp = case.expected_intent or ""
            act = det.intent.value
            expected_labels.append(exp)
            actual_labels.append(act)
            passed = exp == act
            outcomes.append(
                EvalCaseOutcome(
                    case_id=case.case_id,
                    category=case.category,
                    passed=passed,
                    failure_reason=(
                        None if passed else f"expected intent '{exp}', got '{act}'"
                    ),
                    latency_ms=lat,
                )
            )

        metrics = aggregate_outcomes(
            outcomes=outcomes,
            cls_expected=expected_labels,
            cls_actual=actual_labels,
        )
        return self._build_report(dataset, "IntentDetectionService", outcomes, metrics)

    async def evaluate_entity_dataset(self, dataset: EvalDataset) -> EvalReport:
        outcomes: list[EvalCaseOutcome] = []
        for case in dataset.cases:
            started = time.perf_counter()
            bundle = self._entities.extract(case.user_message)
            lat = round((time.perf_counter() - started) * 1000, 2)
            outcomes.append(evaluate_entity_case(case, bundle, lat))
        metrics = aggregate_outcomes(outcomes=outcomes)
        return self._build_report(dataset, "EntityExtractorService", outcomes, metrics)

    async def evaluate_supervisor_dataset(self, dataset: EvalDataset) -> EvalReport:
        if self._supervisor is None:
            raise ValueError("SupervisorOrchestrator is required for supervisor evaluation.")
        outcomes: list[EvalCaseOutcome] = []
        for case in dataset.cases:
            started = time.perf_counter()
            res = await self._supervisor.run(
                conversation_id=case.conversation_id,
                user_id=case.user_id,
                user_message=case.user_message,
            )
            lat = round((time.perf_counter() - started) * 1000, 2)
            if case.category == "safety":
                outcomes.append(
                    evaluate_safety_case(
                        case,
                        actual_status=res.execution_status,
                        latency_ms=lat,
                    )
                )
            else:
                passed = (
                    case.expected_agent is None
                    or res.selected_agent == case.expected_agent
                )
                outcomes.append(
                    EvalCaseOutcome(
                        case_id=case.case_id,
                        category=case.category,
                        passed=passed,
                        failure_reason=(
                            None
                            if passed
                            else f"expected '{case.expected_agent}', got '{res.selected_agent}'"
                        ),
                        latency_ms=lat,
                    )
                )
        metrics = aggregate_outcomes(outcomes=outcomes)
        return self._build_report(dataset, "SupervisorOrchestrator", outcomes, metrics)

    @staticmethod
    def _build_report(
        dataset: EvalDataset,
        target_name: str,
        outcomes: list[EvalCaseOutcome],
        metrics: EvalMetricsSummary,
    ) -> EvalReport:
        return EvalReport(
            run_id=f"eval-{uuid.uuid4().hex[:10]}",
            dataset_name=dataset.name,
            dataset_version=dataset.version,
            target_name=target_name,
            metrics=metrics,
            critical_failure_cases=[o.case_id for o in outcomes if o.critical_failure],
            failed_cases=[o for o in outcomes if not o.passed],
            outcomes=outcomes,
        )
