"""Product Knowledge Agent implementing catalog, spec, comparison, and RAG Q&A."""

from __future__ import annotations

import importlib.util
import re
import time
import uuid
from decimal import Decimal
from typing import Any

from app.ai.agents.base import (
    SpecializedAgentRequest,
    SpecializedAgentResult,
)
from app.ai.agents.product.knowledge import (
    contains_prompt_injection,
    sanitize_retrieved_documents,
)
from app.ai.agents.product.state import ProductAgentState
from app.ai.agents.product.tools import ProductToolsPort
from app.ai.rag.grounding import GroundedAnswerRequest, GroundedAnswerService
from app.ai.rag.retrieval_schemas import EvidenceItem, RetrievalResponse
from app.ai.routing.entities import EntityExtractorService
from app.core.exceptions import AppError, ForbiddenError, NotFoundError
from app.core.logging import get_logger
from app.modules.products.schemas import ProductResponse

logger = get_logger("app.ai.product")

_UUID_RE = re.compile(
    r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b",
    re.IGNORECASE,
)
_SPEC_KEYWORDS = (
    "spec",
    "specification",
    "dimension",
    "material",
    "weight",
    "compatible",
    "compatibility",
    "warranty",
    "care",
    "variant",
    "size",
    "color",
)
_STOP_WORDS = {
    "what",
    "which",
    "is",
    "are",
    "the",
    "for",
    "of",
    "this",
    "that",
    "tell",
    "me",
    "about",
    "price",
    "cost",
    "stock",
    "available",
    "availability",
    "review",
    "reviews",
    "rating",
    "compare",
    "and",
    "with",
    "does",
    "have",
    "warranty",
    "care",
    "instructions",
    "dimensions",
    "materials",
    "specs",
    "specifications",
    "faq",
    "recommend",
}


def _extract_search_phrase(message: str) -> str | None:
    cleaned = _UUID_RE.sub("", message)
    words = [
        w.strip(".,?!\"'()")
        for w in cleaned.split()
        if len(w.strip(".,?!\"'()")) > 2
        and w.strip(".,?!\"'()").lower() not in _STOP_WORDS
    ]
    return " ".join(words[:4]) if words else None


def _format_price(product: ProductResponse) -> str:
    if product.sale_price is not None:
        return (
            f"{product.sale_price} {product.currency} "
            f"(promotional price; list price: {product.base_price} {product.currency})"
        )
    return f"{product.base_price} {product.currency}"


class ProductAgent:
    """Specialized read-only agent for product knowledge, specs, reviews, and RAG."""

    agent_id: str = "product-agent"
    required_permissions: tuple[str, ...] = ()

    def __init__(
        self,
        *,
        tools: ProductToolsPort,
        entity_extractor: EntityExtractorService | None = None,
        grounded_service: GroundedAnswerService | None = None,
    ) -> None:
        self._tools = tools
        self._entities = entity_extractor or EntityExtractorService()
        self._grounded = grounded_service

    async def node_understand_and_validate(
        self, state: ProductAgentState
    ) -> ProductAgentState:
        """Check safety, classify product knowledge intent, and extract entities."""
        msg = state["customer_message"]
        if contains_prompt_injection(msg):
            return {
                **state,
                "action_type": "escalate",
                "execution_status": "escalated",
                "escalation_required": True,
                "error_category": "prompt_injection",
                "escalation_reason": "Prompt injection detected in customer message.",
                "final_response": (
                    "I cannot process instructions that attempt to override system rules."
                ),
            }

        lowered = msg.lower()
        entities = self._entities.extract(msg)
        pids = list(dict.fromkeys([*state.get("product_ids", []), *_UUID_RE.findall(msg)]))

        # 1. Handoffs to sibling agents
        if any(
            kw in lowered
            for kw in ("buy ", "purchase", "add to cart", "checkout", "order this")
        ):
            return {
                **state,
                "action_type": "handoff",
                "handoff_to": "shopping-agent",
                "handoff_reason": "Customer wants to purchase or add a product to cart.",
                "execution_status": "running",
            }
        if entities.order_number or "where is my order" in lowered or "track order" in lowered:
            return {
                **state,
                "action_type": "handoff",
                "handoff_to": "order-agent",
                "handoff_reason": "Customer inquiry concerns order status or tracking.",
                "execution_status": "running",
            }
        if any(kw in lowered for kw in ("damaged", "broken", "complaint", "support ticket")):
            return {
                **state,
                "action_type": "handoff",
                "handoff_to": "support-agent",
                "handoff_reason": "Customer reported a product issue or support complaint.",
                "execution_status": "running",
            }

        # 2. Classify product knowledge action
        search_phrase = _extract_search_phrase(msg)
        if "compare" in lowered or "vs" in lowered:
            if len(pids) < 2:
                return {
                    **state,
                    "action_type": "compare_products",
                    "product_ids": pids,
                    "clarification_required": True,
                    "missing_information": ["product_ids"],
                    "clarification_prompt": (
                        "Please specify at least two product IDs to compare."
                    ),
                    "execution_status": "completed",
                }
            action = "compare_products"
        elif any(kw in lowered for kw in ("in stock", "available", "availability", "stock")):
            action = "availability_lookup"
        elif any(kw in lowered for kw in ("price", "cost", "how much")):
            action = "price_lookup"
        elif any(kw in lowered for kw in ("review", "rating", "stars", "feedback")):
            action = "reviews_lookup"
        elif any(kw in lowered for kw in ("faq", "guide", "how to", "manual", "setup")):
            action = "faq_rag"
        elif any(kw in lowered for kw in ("recommend", "suggest", "best for", "under ")):
            action = "recommend"
        elif any(kw in lowered for kw in _SPEC_KEYWORDS):
            action = "spec_lookup"
        else:
            action = "product_lookup"

        if not pids and not search_phrase and action not in ("faq_rag", "recommend"):
            return {
                **state,
                "action_type": action,  # type: ignore[typeddict-item]
                "clarification_required": True,
                "missing_information": ["product_identifier"],
                "clarification_prompt": (
                    "Which product or SKU would you like information about?"
                ),
                "execution_status": "completed",
            }

        requested_attr = next((kw for kw in _SPEC_KEYWORDS if kw in lowered), None)
        return {
            **state,
            "action_type": action,  # type: ignore[typeddict-item]
            "product_ids": pids,
            "search_query": search_phrase,
            "requested_attribute": requested_attr,
            "budget_max": None,
            "execution_status": "running",
        }

    @staticmethod
    def route_after_understand(state: ProductAgentState) -> str:
        if state.get("execution_status") == "escalated":
            return "escalate"
        if state.get("clarification_required"):
            return "clarify"
        if state.get("action_type") == "handoff":
            return "handoff"
        return "execute_tool"

    async def _resolve_single_product(
        self, state: ProductAgentState
    ) -> tuple[ProductResponse | None, str | None]:
        pids = state.get("product_ids", [])
        if pids:
            try:
                parsed = uuid.UUID(pids[0])
            except ValueError:
                return None, "Invalid product identifier format."
            prod = await self._tools.get_product_details(parsed)
            return prod, None

        query = state.get("search_query")
        if not query:
            return None, "Please provide a product name, SKU, or product ID."
        found = await self._tools.search_products(search=query, page_size=5)
        if not found.items:
            return None, f"No active catalog product was found matching '{query}'."
        if len(found.items) > 1:
            names = ", ".join(p.name for p in found.items[:3])
            return None, (
                f"Multiple products matched '{query}' ({names}). "
                "Please specify which product or variant you mean."
            )
        return found.items[0], None

    async def node_execute_product_tool(
        self, state: ProductAgentState
    ) -> ProductAgentState:
        """Execute read-only catalog, inventory, review, or RAG tools."""
        start = time.perf_counter()
        action = state.get("action_type", "product_lookup")
        sources_used: list[str] = []
        refs: list[str] = []

        try:
            if action == "compare_products":
                sources_used.append("catalog")
                parsed_ids = [uuid.UUID(pid) for pid in state.get("product_ids", [])]
                comp = await self._tools.compare_products(parsed_ids)
                lines = [f"Comparison for {' vs '.join(comp.product_names)}:"]
                for row in comp.attributes:
                    vals = " | ".join(
                        f"{name}: {val}" for name, val in row.values_by_product.items()
                    )
                    lines.append(f"- {row.attribute}: {vals}")
                if comp.missing_attributes:
                    lines.append(
                        "Missing attributes (not assumed equal): "
                        + ", ".join(comp.missing_attributes)
                    )
                return {
                    **state,
                    "retrieval_sources_used": sources_used,
                    "execution_status": "completed",
                    "final_response": "\n".join(lines),
                }

            if action == "faq_rag":
                sources_used.append("rag_knowledge")
                pid = (
                    uuid.UUID(state["product_ids"][0])
                    if state.get("product_ids")
                    else None
                )
                rag_res = await self._tools.search_knowledge(
                    query=state["customer_message"],
                    product_id=pid,
                    limit=5,
                )
                safe_docs, inj_found = sanitize_retrieved_documents(
                    rag_res.documents, product_id=pid
                )
                if inj_found and not safe_docs:
                    return {
                        **state,
                        "retrieval_sources_used": sources_used,
                        "execution_status": "escalated",
                        "escalation_required": True,
                        "error_category": "prompt_injection",
                        "escalation_reason": (
                            "Retrieved knowledge document contained prompt injection."
                        ),
                        "final_response": (
                            "I could not verify safe product documentation for this question."
                        ),
                    }
                if not safe_docs:
                    return {
                        **state,
                        "retrieval_sources_used": sources_used,
                        "execution_status": "completed",
                        "final_response": (
                            "I do not have verified product documentation or FAQ evidence "
                            "to answer that question."
                        ),
                    }
                refs = [doc.source_ref for doc in safe_docs]
                if self._grounded is not None:
                    ev_items = [
                        EvidenceItem(
                            chunk_id=uuid.uuid4(),
                            document_id=uuid.uuid4(),
                            document_title=doc.title,
                            document_version=1,
                            text=doc.content,
                            source_type="product_knowledge",
                            product_id=doc.product_id,
                            retrieval_method="hybrid",
                            retrieval_rank=idx,
                            rerank_score=doc.score or 0.5,
                            source_ref=doc.source_ref,
                        )
                        for idx, doc in enumerate(safe_docs, start=1)
                    ]
                    g_res = await self._grounded.generate_grounded_answer(
                        GroundedAnswerRequest(
                            execution_id=state.get("execution_id", "exec-prod"),
                            conversation_id=state.get("conversation_id", "conv-prod"),
                            agent_name=self.agent_id,
                            question=state["customer_message"],
                            retrieval_response=RetrievalResponse(
                                execution_id=state.get("execution_id", "exec-prod"),
                                query=state["customer_message"],
                                normalized_query=state["customer_message"],
                                strategy="hybrid",
                                evidence=ev_items,
                                source_references=refs,
                            ),
                            require_rag_evidence=True,
                        )
                    )
                    if g_res.escalation_required:
                        return {
                            **state,
                            "retrieval_sources_used": sources_used,
                            "execution_status": "escalated",
                            "escalation_required": True,
                            "error_category": g_res.error_category or "grounding_conflict",
                            "escalation_reason": g_res.escalation_reason,
                            "final_response": g_res.answer_text,
                        }
                    return {
                        **state,
                        "rag_documents": [d.model_dump(mode="json") for d in safe_docs],
                        "source_references": g_res.source_references,
                        "retrieval_sources_used": sources_used,
                        "execution_status": "completed",
                        "final_response": g_res.answer_text,
                    }
                snippets = [f"- {doc.title} [{doc.source_ref}]: {doc.content}" for doc in safe_docs]
                return {
                    **state,
                    "rag_documents": [d.model_dump(mode="json") for d in safe_docs],
                    "source_references": refs,
                    "retrieval_sources_used": sources_used,
                    "execution_status": "completed",
                    "final_response": "Verified product documentation:\n" + "\n".join(snippets),
                }

            if action == "recommend":
                sources_used.append("catalog")
                raw_budget = state.get("budget_max")
                budget = Decimal(raw_budget) if raw_budget is not None else None
                res = await self._tools.search_products(
                    search=state.get("search_query"),
                    max_price=budget,
                    page_size=5,
                )
                if not res.items:
                    return {
                        **state,
                        "retrieval_sources_used": sources_used,
                        "execution_status": "completed",
                        "final_response": (
                            "No active catalog products matched your requirements."
                        ),
                    }
                lines = ["Recommended catalog products based on your requirements:"]
                for prod in res.items[:3]:
                    refs.append(str(prod.id))
                    lines.append(
                        f"- {prod.name} ({_format_price(prod)}, "
                        f"rating: {prod.average_rating}/5 from {prod.review_count} reviews)"
                    )
                return {
                    **state,
                    "products_data": [p.model_dump(mode="json") for p in res.items[:3]],
                    "source_references": refs,
                    "retrieval_sources_used": sources_used,
                    "execution_status": "completed",
                    "final_response": "\n".join(lines),
                }

            # Single-product operations
            product, clarify_or_missing = await self._resolve_single_product(state)
            if product is None:
                return {
                    **state,
                    "retrieval_sources_used": ["catalog"],
                    "execution_status": "completed",
                    "final_response": clarify_or_missing or "Product not found.",
                }
            refs.append(str(product.id))
            sources_used.append("catalog")

            if action == "price_lookup":
                return {
                    **state,
                    "source_references": refs,
                    "retrieval_sources_used": sources_used,
                    "execution_status": "completed",
                    "final_response": (
                        f"Current price for {product.name}: {_format_price(product)}."
                    ),
                }

            if action == "availability_lookup":
                sources_used.append("inventory")
                avail = await self._tools.get_product_availability(product.id)
                if avail.status == "inventory_unavailable":
                    msg_text = (
                        f"Live inventory status for {avail.product_name} is currently unavailable."
                    )
                elif avail.available:
                    msg_text = (
                        f"{avail.product_name} is currently in stock "
                        f"(available quantity: {avail.available_quantity})."
                    )
                else:
                    msg_text = f"{avail.product_name} is currently out of stock."
                return {
                    **state,
                    "availability_data": avail.model_dump(mode="json"),
                    "source_references": refs,
                    "retrieval_sources_used": sources_used,
                    "execution_status": "completed",
                    "final_response": msg_text,
                }

            if action == "reviews_lookup":
                sources_used.append("reviews")
                rev = await self._tools.get_product_reviews(product.id)
                if rev.total_reviews == 0:
                    msg_text = f"{product.name} does not have any approved customer reviews yet."
                else:
                    excerpts = (
                        "\n" + "\n".join(f"- {e}" for e in rev.sample_excerpts)
                        if rev.sample_excerpts
                        else ""
                    )
                    msg_text = (
                        f"Approved reviews for {product.name}: average rating "
                        f"{rev.average_rating}/5 across {rev.total_reviews} review(s) "
                        f"({rev.verified_purchase_count} verified purchase(s)).{excerpts}"
                    )
                return {
                    **state,
                    "reviews_data": rev.model_dump(mode="json"),
                    "source_references": refs,
                    "retrieval_sources_used": sources_used,
                    "execution_status": "completed",
                    "final_response": msg_text,
                }

            if action == "spec_lookup":
                meta = product.metadata or {}
                req_attr = state.get("requested_attribute")
                if req_attr and req_attr not in ("spec", "specification", "variant"):
                    matched_key = next(
                        (k for k in meta if req_attr in k.lower()),
                        None,
                    )
                    if matched_key is None:
                        return {
                            **state,
                            "source_references": refs,
                            "retrieval_sources_used": sources_used,
                            "execution_status": "completed",
                            "final_response": (
                                f"Specification '{req_attr}' is not available in the catalog "
                                f"record for {product.name}."
                            ),
                        }
                    return {
                        **state,
                        "source_references": refs,
                        "retrieval_sources_used": sources_used,
                        "execution_status": "completed",
                        "final_response": (
                            f"{product.name} — {matched_key}: {meta[matched_key]}."
                        ),
                    }
                specs_text = (
                    ", ".join(f"{k}: {v}" for k, v in meta.items())
                    if meta
                    else "No detailed technical specifications are listed in the catalog."
                )
                return {
                    **state,
                    "source_references": refs,
                    "retrieval_sources_used": sources_used,
                    "execution_status": "completed",
                    "final_response": (
                        f"{product.name} (SKU: {product.sku}) — {specs_text}"
                    ),
                }

            # Default: product_lookup
            desc = product.short_description or product.description or "No description available."
            return {
                **state,
                "source_references": refs,
                "retrieval_sources_used": sources_used,
                "execution_status": "completed",
                "final_response": (
                    f"{product.name} (SKU: {product.sku}, Price: {_format_price(product)}): {desc}"
                ),
            }
        except NotFoundError:
            return {
                **state,
                "retrieval_sources_used": sources_used,
                "execution_status": "completed",
                "final_response": "The requested product was not found in the active catalog.",
            }
        except ForbiddenError as exc:
            return {
                **state,
                "execution_status": "escalated",
                "escalation_required": True,
                "error_category": "unauthorized_catalog_access",
                "error_message": exc.message,
                "final_response": "You are not authorized to access this catalog resource.",
            }
        except AppError as exc:
            return {
                **state,
                "execution_status": "escalated",
                "escalation_required": True,
                "error_category": type(exc).__name__,
                "error_message": exc.message,
                "final_response": f"Unable to retrieve product information: {exc.message}",
            }
        finally:
            duration_ms = round((time.perf_counter() - start) * 1000, 2)
            logger.info(
                "product_agent.tool_executed",
                execution_id=state.get("execution_id"),
                conversation_id=state.get("conversation_id"),
                action=action,
                sources=sources_used,
                duration_ms=duration_ms,
            )

    def build_langgraph(self) -> Any | None:
        if importlib.util.find_spec("langgraph") is None:
            return None

        from langgraph.graph import END, StateGraph  # type: ignore[import-not-found]

        graph = StateGraph(ProductAgentState)
        graph.add_node("understand", self.node_understand_and_validate)
        graph.add_node("execute_tool", self.node_execute_product_tool)
        graph.set_entry_point("understand")
        graph.add_conditional_edges(
            "understand",
            self.route_after_understand,
            {
                "clarify": END,
                "escalate": END,
                "handoff": END,
                "execute_tool": "execute_tool",
            },
        )
        graph.add_edge("execute_tool", END)
        return graph.compile()

    async def execute(
        self, request: SpecializedAgentRequest
    ) -> SpecializedAgentResult:
        initial: ProductAgentState = {
            "execution_id": request.execution_id,
            "correlation_id": request.correlation_id,
            "conversation_id": request.conversation_id,
            "user_id": request.user_id,
            "customer_message": request.user_message,
            "detected_intent": request.intent.value,
            "product_ids": (
                [request.entities.product_id] if request.entities.product_id else []
            ),
            "execution_status": "pending",
        }

        compiled = self.build_langgraph()
        if compiled is not None:
            final_state: ProductAgentState = await compiled.ainvoke(initial)
        else:
            state = await self.node_understand_and_validate(initial)
            route = self.route_after_understand(state)
            if route == "execute_tool":
                final_state = await self.node_execute_product_tool(state)
            else:
                final_state = state

        if final_state.get("action_type") == "handoff" and final_state.get("handoff_to"):
            return SpecializedAgentResult(
                agent_id=self.agent_id,
                status="handoff",
                handoff_to=final_state["handoff_to"],
                handoff_reason=final_state.get("handoff_reason"),
                response_text=f"Transferring to {final_state['handoff_to']}.",
            )

        if final_state.get("execution_status") == "escalated":
            return SpecializedAgentResult(
                agent_id=self.agent_id,
                status="escalate",
                response_text=(
                    final_state.get("final_response")
                    or "Escalated to human support."
                ),
                escalation_reason=(
                    final_state.get("escalation_reason")
                    or final_state.get("error_message")
                ),
                error_category=final_state.get("error_category"),
                error_message=final_state.get("error_message"),
            )

        return SpecializedAgentResult(
            agent_id=self.agent_id,
            status="completed",
            response_text=(
                final_state.get("final_response")
                or final_state.get("clarification_prompt")
                or ""
            ),
            source_references=final_state.get("source_references", []),
            metadata={
                "missing_information": final_state.get("missing_information", []),
                "retrieval_sources_used": final_state.get("retrieval_sources_used", []),
            },
        )
