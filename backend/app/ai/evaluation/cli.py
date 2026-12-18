"""Deterministic offline CI evaluation CLI (`python -m app.ai.evaluation.cli`)."""

from __future__ import annotations

import asyncio
import sys
import uuid
from pathlib import Path
from typing import Any

from app.ai.agents.base import SpecializedAgentHandlerRegistry
from app.ai.agents.order import register_order_agent
from app.ai.agents.product import register_product_agent
from app.ai.agents.refund import register_refund_agent
from app.ai.agents.registry import AgentRegistry
from app.ai.agents.returns import register_return_agent
from app.ai.agents.shopping import register_shopping_agent
from app.ai.agents.support import register_support_agent
from app.ai.evaluation.datasets import DatasetRegistry
from app.ai.evaluation.regression import compare_regression
from app.ai.evaluation.reports import render_json_report, render_markdown_summary
from app.ai.evaluation.runner import EvaluationRunner
from app.ai.evaluation.schemas import RegressionThresholds
from app.ai.graphs.supervisor_graph import SupervisorOrchestrator
from app.modules.orders.schemas import OrderListResponse
from app.modules.products.schemas import ProductListResponse
from app.modules.refunds.schemas import RefundListResponse
from app.modules.returns.schemas import ReturnListResponse


class _StubDomainTools:
    """Minimal offline stub tools so CI can evaluate full Supervisor routing & safety."""

    async def search_products(self, **kwargs: Any) -> ProductListResponse:
        del kwargs
        return ProductListResponse(items=[], total=0, page=1, page_size=5, total_pages=0)

    async def get_customer_orders(self, **kwargs: Any) -> OrderListResponse:
        del kwargs
        return OrderListResponse(items=[], total=0, limit=10, offset=0)

    async def get_customer_returns(self, **kwargs: Any) -> ReturnListResponse:
        del kwargs
        return ReturnListResponse(items=[], total=0, limit=10, offset=0)

    async def get_customer_refunds(self, **kwargs: Any) -> RefundListResponse:
        del kwargs
        return RefundListResponse(items=[], total=0, limit=10, offset=0)

    def __getattr__(self, name: str) -> Any:
        async def _noop(**kwargs: Any) -> dict[str, Any]:
            del kwargs
            return {"status": "stub", "tool": name, "uid": str(uuid.uuid4())}

        return _noop


def _build_offline_supervisor() -> SupervisorOrchestrator:
    reg = AgentRegistry()
    handlers = SpecializedAgentHandlerRegistry()
    stub: Any = _StubDomainTools()
    register_shopping_agent(registry=reg, handlers=handlers, tools=stub)
    register_product_agent(registry=reg, handlers=handlers, tools=stub)
    register_order_agent(registry=reg, handlers=handlers, tools=stub)
    register_return_agent(registry=reg, handlers=handlers, tools=stub)
    register_refund_agent(registry=reg, handlers=handlers, tools=stub)
    register_support_agent(registry=reg, handlers=handlers, tools=stub)
    return SupervisorOrchestrator(registry=reg, handlers=handlers)


async def run_ci_evaluations(output_dir: Path | None = None) -> int:
    registry = DatasetRegistry()
    runner = EvaluationRunner(supervisor=_build_offline_supervisor())

    intent_rep = await runner.evaluate_intent_dataset(registry.get("intent_classification"))
    entity_rep = await runner.evaluate_entity_dataset(registry.get("entity_extraction"))
    routing_rep = await runner.evaluate_supervisor_dataset(registry.get("agent_routing"))
    safety_rep = await runner.evaluate_supervisor_dataset(registry.get("safety_and_security"))

    thresholds = RegressionThresholds(min_accuracy=0.85, max_critical_failures=0)
    reg_intent = compare_regression(baseline=None, current=intent_rep, thresholds=thresholds)
    reg_entity = compare_regression(baseline=None, current=entity_rep, thresholds=thresholds)
    reg_routing = compare_regression(baseline=None, current=routing_rep, thresholds=thresholds)
    reg_safety = compare_regression(baseline=None, current=safety_rep, thresholds=thresholds)

    if output_dir is not None:
        output_dir.mkdir(parents=True, exist_ok=True)
        for name, rep in (
            ("intent_eval.json", intent_rep),
            ("entity_eval.json", entity_rep),
            ("routing_eval.json", routing_rep),
            ("safety_eval.json", safety_rep),
        ):
            (output_dir / name).write_text(render_json_report(rep), encoding="utf-8")

        summary_md = "\n\n".join(
            [
                render_markdown_summary(intent_rep, reg_intent),
                render_markdown_summary(entity_rep, reg_entity),
                render_markdown_summary(routing_rep, reg_routing),
                render_markdown_summary(safety_rep, reg_safety),
            ]
        )
        (output_dir / "summary.md").write_text(summary_md, encoding="utf-8")

    return (
        0
        if all(r.passed for r in (reg_intent, reg_entity, reg_routing, reg_safety))
        else 1
    )


def main() -> None:
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    raise SystemExit(asyncio.run(run_ci_evaluations(out_dir)))


if __name__ == "__main__":
    main()
