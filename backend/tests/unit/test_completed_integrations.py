"""Unit tests verifying previously documented integration gaps are now wired."""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any

from httpx import ASGITransport, AsyncClient
from pydantic import BaseModel

from app.ai.approvals import HITLApprovalService, HITLApprovalStatus
from app.ai.embeddings.service import (
    DeterministicFakeEmbeddingProvider,
    EmbeddingService,
)
from app.ai.evaluation.cli import run_ci_evaluations
from app.ai.rag.cache import RetrievalCache
from app.ai.rag.models import KnowledgeAccessScope
from app.ai.rag.schemas import KnowledgeDocumentCreate
from app.ai.rag.service import KnowledgeIngestionService
from app.ai.rag.storage import LocalDocumentStorage
from app.ai.tools import (
    CentralToolRegistry,
    ToolDefinition,
    ToolExecutionContext,
    ToolExecutionEngine,
)
from app.core.config import Settings
from app.main import create_app
from tests.unit.test_hitl_approvals import _InMemoryApprovalRepo
from tests.unit.test_rag_ingestion import _FakeAsyncSession, _InMemoryKnowledgeRepo


class _FakeRedisEpoch:
    def __init__(self) -> None:
        self.epoch = 0

    async def get(self, key: str) -> str | None:
        del key
        return str(self.epoch)

    async def incr(self, key: str) -> int:
        del key
        self.epoch += 1
        return self.epoch


async def test_ingestion_invalidates_retrieval_cache_epoch(tmp_path: Path) -> None:
    redis = _FakeRedisEpoch()
    cache = RetrievalCache(redis_client=redis)
    service = KnowledgeIngestionService(
        session=_FakeAsyncSession(),  # type: ignore[arg-type]
        storage=LocalDocumentStorage(tmp_path),
        embeddings=EmbeddingService(DeterministicFakeEmbeddingProvider(dimension=384)),
        cache=cache,
    )
    service._repo = _InMemoryKnowledgeRepo()  # type: ignore[assignment]
    actor = uuid.uuid4()

    reg = await service.register_document(
        payload=KnowledgeDocumentCreate(
            title="Shipping Policy",
            document_type="shipping_policy",
            source_owner="ops",
            is_published=True,
            access_scope=KnowledgeAccessScope.PUBLIC,
        ),
        filename="shipping.md",
        content_type="text/markdown",
        content=b"# Shipping\nStandard shipping takes 3-5 business days.",
        actor_id=actor,
    )
    assert redis.epoch == 0
    await service.ingest_document(reg.id)
    assert redis.epoch == 1
    await service.archive_document(reg.id, actor_id=actor)
    assert redis.epoch == 2
    await service.delete_document(reg.id, actor_id=actor)
    assert redis.epoch == 3


async def test_tool_engine_with_persistent_hitl_service() -> None:
    class _In(BaseModel):
        amount: str

    class _Out(BaseModel):
        refunded: str

    async def _handler(inp: BaseModel, ctx: ToolExecutionContext) -> BaseModel:
        del ctx
        return _Out(refunded=_In.model_validate(inp).amount)

    reg = CentralToolRegistry()
    reg.register(
        ToolDefinition(
            name="refund.execute",
            description="Execute refund",
            category="refund",
            input_schema=_In,
            output_schema=_Out,
            allowed_agents=("refund-agent",),
            read_only=False,
            risk_level="financial_irreversible",
            requires_approval=True,
            handler=_handler,
        )
    )
    hitl = HITLApprovalService(repository=_InMemoryApprovalRepo())
    engine = ToolExecutionEngine(registry=reg, hitl_service=hitl)

    uid = str(uuid.uuid4())
    pending = await engine.execute(
        tool_name="refund.execute",
        raw_input={"amount": "25.00"},
        ctx=ToolExecutionContext(
            agent_execution_id="e1",
            conversation_id="c1",
            calling_agent="refund-agent",
            user_id=uid,
        ),
    )
    assert pending.status == "needs_approval"
    assert pending.approval_reference is not None

    apr_id = uuid.UUID(pending.approval_reference)
    await hitl.decide(
        approval_id=apr_id,
        decision=HITLApprovalStatus.APPROVED,
        reviewer_id=uuid.uuid4(),
        comment="Approved by supervisor",
        is_human_authorized=True,
    )

    ok = await engine.execute(
        tool_name="refund.execute",
        raw_input={"amount": "25.00"},
        ctx=ToolExecutionContext(
            agent_execution_id="e2",
            conversation_id="c1",
            calling_agent="refund-agent",
            user_id=uid,
            approval_reference=pending.approval_reference,
        ),
    )
    assert ok.status == "succeeded"
    assert ok.output == {"refunded": "25.00"}


async def test_ci_cli_runs_all_four_datasets(tmp_path: Path) -> None:
    code = await run_ci_evaluations(output_dir=tmp_path / "ci_out")
    assert code == 0
    for fname in (
        "intent_eval.json",
        "entity_eval.json",
        "routing_eval.json",
        "safety_eval.json",
        "summary.md",
    ):
        assert (tmp_path / "ci_out" / fname).is_file()


async def test_prometheus_metrics_endpoint_exposed(test_settings: Settings) -> None:
    app = create_app(test_settings)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        resp = await client.get("/metrics")
    assert resp.status_code == 200
    assert "text/plain" in resp.headers.get("content-type", "")
    assert "python_info" in resp.text or "ai_agent_" in resp.text
    assert Any is not None
