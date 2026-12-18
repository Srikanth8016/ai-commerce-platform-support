"""Shopping Agent implementing product discovery, recommendations, and comparison."""

from __future__ import annotations

import importlib.util
import re
import time
import uuid
from typing import Any

from app.ai.agents.base import (
    SpecializedAgentRequest,
    SpecializedAgentResult,
)
from app.ai.agents.shopping.comparison import ProductComparisonService
from app.ai.agents.shopping.preferences import (
    InMemoryShoppingMemoryStore,
    ShoppingPreferenceExtractor,
)
from app.ai.agents.shopping.ranking import ProductRecommendationEngine, RankedProduct
from app.ai.agents.shopping.state import ShoppingPreferences, ShoppingState
from app.ai.agents.shopping.tools import (
    ShoppingToolsPort,
    fetch_products_for_comparison,
)
from app.ai.llm.groq_client import GroqLLMService
from app.ai.rag.grounding import GroundedAnswerRequest, GroundedAnswerResult, GroundedAnswerService
from app.ai.rag.models import KnowledgeAccessScope
from app.ai.rag.retrieval import RagRetrievalService
from app.ai.rag.retrieval_schemas import RetrievalFilter
from app.ai.routing.taxonomy import CustomerIntent
from app.core.logging import get_logger
from app.modules.products.schemas import ProductResponse

logger = get_logger("app.ai.shopping")

_UUID_RE = re.compile(
    r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b",
    re.IGNORECASE,
)


class ShoppingAgent:
    """Specialized agent for product search, recommendations, and comparison."""

    agent_id: str = "shopping-agent"
    required_permissions: tuple[str, ...] = ()

    def __init__(
        self,
        *,
        tools: ShoppingToolsPort,
        llm_service: GroqLLMService | None = None,
        ranking_engine: ProductRecommendationEngine | None = None,
        comparison_service: ProductComparisonService | None = None,
        preference_extractor: ShoppingPreferenceExtractor | None = None,
        memory_store: InMemoryShoppingMemoryStore | None = None,
        retrieval_service: RagRetrievalService | None = None,
        grounded_service: GroundedAnswerService | None = None,
    ) -> None:
        self._tools = tools
        self._llm = llm_service
        self._ranking = ranking_engine or ProductRecommendationEngine()
        self._comparison = comparison_service or ProductComparisonService()
        self._extractor = preference_extractor or ShoppingPreferenceExtractor()
        self._memory = memory_store or InMemoryShoppingMemoryStore()
        self._retrieval = retrieval_service
        self._grounded = grounded_service

    async def generate_grounded_guidance(
        self,
        *,
        execution_id: str,
        conversation_id: str,
        question: str,
        structured_facts: dict[str, Any],
        product_id: uuid.UUID | None = None,
    ) -> GroundedAnswerResult | None:
        """Optionally enrich shopping guidance using PUBLIC RAG + authoritative catalog facts."""
        if self._retrieval is None or self._grounded is None:
            return None
        ret = await self._retrieval.retrieve(
            query=question,
            filters=RetrievalFilter(
                product_id=product_id,
                access_scope=KnowledgeAccessScope.PUBLIC,
                published_only=True,
            ),
            strategy="hybrid",
            top_k=4,
        )
        return await self._grounded.generate_grounded_answer(
            GroundedAnswerRequest(
                execution_id=execution_id,
                conversation_id=conversation_id,
                agent_name=self.agent_id,
                question=question,
                structured_facts=structured_facts,
                retrieval_response=ret,
            )
        )

    async def node_extract_and_check_clarification(
        self, state: ShoppingState
    ) -> ShoppingState:
        """Extract preferences, merge conversation memory, and check clarity."""
        msg = state["customer_message"]
        extracted = self._extractor.extract(msg)
        merged = self._memory.upsert(state["conversation_id"], extracted)

        intent = state.get("intent", CustomerIntent.PRODUCT_SEARCH.value)
        product_ids = _UUID_RE.findall(msg)

        # Clarification only when genuinely underspecified
        lowered = msg.strip().lower()
        needs_budget = (
            intent == CustomerIntent.PRODUCT_RECOMMENDATION.value
            and merged.budget_max is None
            and not merged.required_features
            and len(lowered.split()) <= 4
        )
        if needs_budget and "laptop" in lowered:
            return {
                **state,
                "clarification_prompt": (
                    "Will you mainly use the laptop for programming, office work, "
                    "gaming, or general use, and what is your approximate budget?"
                ),
                "missing_information": ["use_case", "budget"],
                "execution_status": "completed",
            }
        if needs_budget:
            return {
                **state,
                "clarification_prompt": "What is your approximate budget?",
                "missing_information": ["budget"],
                "execution_status": "completed",
            }

        return {
            **state,
            "budget_min": merged.budget_min,
            "budget_max": merged.budget_max,
            "search_keywords": merged.search_keywords,
            "brand_preferences": merged.brand_preferences,
            "required_features": merged.required_features,
            "excluded_features": merged.excluded_features,
            "matching_product_ids": product_ids,
            "execution_status": "running",
        }

    @staticmethod
    def route_after_extract(state: ShoppingState) -> str:
        if state.get("clarification_prompt"):
            return "clarify"
        return "execute_tools"

    async def node_execute_tools_and_respond(
        self, state: ShoppingState
    ) -> ShoppingState:
        """Query backend catalog tools, rank/compare, and build grounded response."""
        started = time.perf_counter()
        intent = state.get("intent", CustomerIntent.PRODUCT_SEARCH.value)
        product_ids = state.get("matching_product_ids", [])

        # 1. Comparison workflow
        if intent == CustomerIntent.PRODUCT_COMPARISON.value and len(product_ids) >= 2:
            products, invalid_ids = await fetch_products_for_comparison(
                self._tools, product_ids
            )
            if not products:
                return {
                    **state,
                    "execution_status": "completed",
                    "final_response": (
                        "None of the specified product IDs could be found in our "
                        "active catalog."
                    ),
                }
            matrix = self._comparison.compare(products, missing_product_ids=invalid_ids)
            summary_lines = [
                f"- {item.name} ({item.brand}): {item.currency} {item.price} | "
                f"Available: {'Yes' if item.available else 'No'} | "
                f"Rating: {item.average_rating}/5 ({item.review_count} reviews)"
                for item in matrix.items
            ]
            note = (
                f"\nUnavailable IDs skipped: {', '.join(invalid_ids)}."
                if invalid_ids
                else ""
            )
            return {
                **state,
                "comparison_results": matrix.model_dump(mode="json"),
                "matching_product_ids": [item.product_id for item in matrix.items],
                "execution_status": "completed",
                "final_response": "Product Comparison:\n" + "\n".join(summary_lines) + note,
            }

        # 2. Single product detail / availability inquiry
        if (
            intent
            in (
                CustomerIntent.PRODUCT_DETAILS.value,
                CustomerIntent.PRODUCT_AVAILABILITY.value,
                CustomerIntent.PRODUCT_PRICE.value,
            )
            and product_ids
        ):
            pid = uuid.UUID(product_ids[0])
            product = await self._tools.get_product_details(pid)
            avail = await self._tools.get_product_availability(pid)
            price = (
                product.sale_price
                if product.sale_price is not None
                else product.base_price
            )
            stock_text = (
                f"{avail.available_quantity} units available"
                if avail.available_quantity is not None
                else ("In stock" if avail.available else "Out of stock")
            )
            return {
                **state,
                "matching_product_ids": [str(product.id)],
                "product_results": [product.model_dump(mode="json")],
                "execution_status": "completed",
                "final_response": (
                    f"{product.name} ({product.brand or 'Unbranded'}): "
                    f"{product.currency} {price} — {stock_text}. "
                    f"(Product ID: {product.id})"
                ),
            }

        # 3. Search & Recommendation workflow
        search_query = " ".join(state.get("search_keywords", [])) or None
        search_resp = await self._tools.search_products(
            search=search_query,
            min_price=state.get("budget_min"),
            max_price=state.get("budget_max"),
            page=1,
            page_size=10,
        )

        if not search_resp.items:
            return {
                **state,
                "matching_product_ids": [],
                "execution_status": "completed",
                "final_response": (
                    "No active products matched your current criteria. Try broadening "
                    "your budget or search keywords."
                ),
            }

        prefs = ShoppingPreferences(
            search_keywords=state.get("search_keywords", []),
            budget_min=state.get("budget_min"),
            budget_max=state.get("budget_max"),
            brand_preferences=state.get("brand_preferences", []),
            required_features=state.get("required_features", []),
            excluded_features=state.get("excluded_features", []),
        )
        ranked = self._ranking.rank(search_resp.items, prefs, limit=5)
        duration_ms = (time.perf_counter() - started) * 1000.0
        logger.info(
            "shopping_search_ranked",
            conversation_id=state["conversation_id"],
            execution_id=state["execution_id"],
            matching_count=len(search_resp.items),
            ranked_count=len(ranked),
            duration_ms=round(duration_ms, 2),
        )

        if not ranked:
            return {
                **state,
                "matching_product_ids": [],
                "execution_status": "completed",
                "final_response": (
                    "No products matched after applying your feature preferences."
                ),
            }

        verified_ids = [item.product_id for item in ranked]
        response_text = self._format_ranked_response(ranked, search_resp.items)
        return {
            **state,
            "matching_product_ids": verified_ids,
            "recommendation_results": [r.model_dump(mode="json") for r in ranked],
            "execution_status": "completed",
            "final_response": response_text,
        }

    @staticmethod
    def _format_ranked_response(
        ranked: list[RankedProduct],
        _raw_products: list[ProductResponse],
    ) -> str:
        lines = ["Here are the top matching products from our catalog:"]
        for item in ranked:
            reasons = f" ({'; '.join(item.match_reasons)})" if item.match_reasons else ""
            avail_label = "In stock" if item.available else "Currently unavailable"
            lines.append(
                f"- {item.name}: {item.currency} {item.effective_price} | "
                f"{avail_label} | Rating: {item.average_rating}/5 "
                f"[ID: {item.product_id}]{reasons}"
            )
        return "\n".join(lines)

    def build_langgraph(self) -> Any | None:
        if importlib.util.find_spec("langgraph") is None:
            return None

        from langgraph.graph import END, StateGraph  # type: ignore[import-not-found]

        graph = StateGraph(ShoppingState)
        graph.add_node("extract", self.node_extract_and_check_clarification)
        graph.add_node("execute_tools", self.node_execute_tools_and_respond)
        graph.set_entry_point("extract")
        graph.add_conditional_edges(
            "extract",
            self.route_after_extract,
            {
                "clarify": END,
                "execute_tools": "execute_tools",
            },
        )
        graph.add_edge("execute_tools", END)
        return graph.compile()

    async def execute(
        self, request: SpecializedAgentRequest
    ) -> SpecializedAgentResult:
        """Execute Shopping Agent workflow for SupervisorOrchestrator."""
        initial: ShoppingState = {
            "execution_id": request.execution_id,
            "correlation_id": request.correlation_id,
            "conversation_id": request.conversation_id,
            "user_id": request.user_id,
            "customer_message": request.user_message,
            "intent": request.intent.value,
            "extracted_entities": request.entities.model_dump(mode="json"),
            "execution_status": "pending",
        }

        compiled = self.build_langgraph()
        if compiled is not None:
            final_state: ShoppingState = await compiled.ainvoke(initial)
        else:
            state = await self.node_extract_and_check_clarification(initial)
            if self.route_after_extract(state) == "clarify":
                final_state = state
            else:
                final_state = await self.node_execute_tools_and_respond(state)

        response_text = (
            final_state.get("clarification_prompt")
            or final_state.get("final_response")
            or "How can I help you find a product today?"
        )
        return SpecializedAgentResult(
            agent_id=self.agent_id,
            status="completed",
            response_text=response_text,
            source_references=final_state.get("matching_product_ids", []),
            metadata={
                "missing_information": final_state.get("missing_information", []),
                "comparison_results": final_state.get("comparison_results"),
            },
        )
