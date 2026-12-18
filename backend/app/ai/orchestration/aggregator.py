"""Structured result validation and aggregation for specialized agent outputs."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.ai.agents.base import SpecializedAgentResult
from app.ai.llm.exceptions import LLMResponseValidationError


class AggregatedAgentOutput(BaseModel):
    """Validated, customer-safe aggregated response preserving source references."""

    final_response: str
    source_references: list[str] = Field(default_factory=list)
    contributing_agents: list[str] = Field(default_factory=list)


class ResultAggregatorService:
    """Validates specialized agent outputs and aggregates safe customer responses."""

    def validate_result(self, raw_result: object) -> SpecializedAgentResult:
        """Ensure a specialized agent returned a valid SpecializedAgentResult."""
        if not isinstance(raw_result, SpecializedAgentResult):
            raise LLMResponseValidationError(
                "Specialized agent returned an invalid or unverified result object."
            )
        return raw_result

    def aggregate(
        self,
        results: list[SpecializedAgentResult],
    ) -> AggregatedAgentOutput:
        """Combine validated agent results while preserving source references."""
        if not results:
            raise LLMResponseValidationError("No agent results available to aggregate.")

        validated = [self.validate_result(item) for item in results]
        parts: list[str] = []
        sources: list[str] = []
        agents: list[str] = []

        for item in validated:
            agents.append(item.agent_id)
            if item.response_text.strip():
                parts.append(item.response_text.strip())
            for ref in item.source_references:
                if ref not in sources:
                    sources.append(ref)

        combined = "\n\n".join(parts) if parts else "Your request has been processed."
        return AggregatedAgentOutput(
            final_response=combined,
            source_references=sources,
            contributing_agents=agents,
        )
