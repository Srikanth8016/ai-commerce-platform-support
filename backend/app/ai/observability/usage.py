"""Configurable token usage and estimated cost tracking."""

from __future__ import annotations

from datetime import UTC, datetime

from pydantic import BaseModel, Field


class ModelPricingRate(BaseModel):
    """Explicitly configured per-1M token USD pricing (never hardcoded)."""

    input_per_1m_usd: float = Field(ge=0.0)
    output_per_1m_usd: float = Field(ge=0.0)


class UsageRecord(BaseModel):
    """Single LLM usage observation with optional configured cost estimate."""

    conversation_id: str
    execution_id: str
    agent_name: str
    model: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    estimated_cost_usd: float | None = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))


class UsageAggregation(BaseModel):
    """Aggregated token & estimated cost summary."""

    request_count: int = 0
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    estimated_cost_usd: float | None = None


class TokenUsageTracker:
    """Tracks per-agent and per-conversation LLM usage without inventing missing counts."""

    def __init__(
        self, *, pricing_rates: dict[str, ModelPricingRate] | None = None
    ) -> None:
        self._rates: dict[str, ModelPricingRate] = pricing_rates or {}
        self.records: list[UsageRecord] = []

    def record(
        self,
        *,
        conversation_id: str,
        execution_id: str,
        agent_name: str,
        model: str,
        input_tokens: int | None = None,
        output_tokens: int | None = None,
        total_tokens: int | None = None,
    ) -> UsageRecord:
        computed_total = total_tokens
        if (
            computed_total is None
            and input_tokens is not None
            and output_tokens is not None
        ):
            computed_total = input_tokens + output_tokens

        est_cost: float | None = None
        rate = self._rates.get(model)
        if rate is not None and input_tokens is not None and output_tokens is not None:
            est_cost = round(
                (input_tokens / 1_000_000.0) * rate.input_per_1m_usd
                + (output_tokens / 1_000_000.0) * rate.output_per_1m_usd,
                6,
            )

        rec = UsageRecord(
            conversation_id=conversation_id,
            execution_id=execution_id,
            agent_name=agent_name,
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=computed_total,
            estimated_cost_usd=est_cost,
        )
        self.records.append(rec)
        return rec

    def summarize(
        self,
        *,
        conversation_id: str | None = None,
        agent_name: str | None = None,
    ) -> UsageAggregation:
        rows = [
            r
            for r in self.records
            if (conversation_id is None or r.conversation_id == conversation_id)
            and (agent_name is None or r.agent_name == agent_name)
        ]
        if not rows:
            return UsageAggregation()

        in_vals = [r.input_tokens for r in rows if r.input_tokens is not None]
        out_vals = [r.output_tokens for r in rows if r.output_tokens is not None]
        tot_vals = [r.total_tokens for r in rows if r.total_tokens is not None]
        cost_vals = [
            r.estimated_cost_usd for r in rows if r.estimated_cost_usd is not None
        ]
        return UsageAggregation(
            request_count=len(rows),
            input_tokens=sum(in_vals) if in_vals else None,
            output_tokens=sum(out_vals) if out_vals else None,
            total_tokens=sum(tot_vals) if tot_vals else None,
            estimated_cost_usd=round(sum(cost_vals), 6) if cost_vals else None,
        )
