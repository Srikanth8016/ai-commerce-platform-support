# Backend AI Agent Architecture & Orchestration Foundation (Phase 7.0)

## Overview

The `backend/app/ai/` package implements the modular-monolith foundation for LangGraph-based multi-agent orchestration using **Groq** as the sole LLM provider.

```mermaid
flowchart LR
    API["Admin AI Router (/api/v1/admin/ai/*)"] --> Exec["AgentExecutionService"]
    Exec --> Reg["AgentRegistry"]
    Exec --> Guard["GuardrailService"]
    Exec --> Graph["FoundationalOrchestrator (LangGraph)"]
    Graph --> State["AgentState (TypedDict)"]
    Graph --> LLM["GroqLLMService (Groq / ChatGroq)"]
    Exec --> Obs["AiObservabilityService (structlog)"]
```

## Directory Structure (`backend/app/ai/`)

- `llm/groq_client.py` — `GroqLLMService` reading `GROQ_API_KEY` (`SecretStr`), `GROQ_DEFAULT_MODEL`, `GROQ_FAST_MODEL`, and `GROQ_TIMEOUT_SECONDS` from Pydantic `Settings`.
- `state/agent_state.py` — `AgentState`, `AgentExecutionContext`, `AgentExecutionResult`, and `validate_agent_state`.
- `prompts/registry.py` — Versioned `PromptTemplateSpec` catalog with required-variable validation.
- `guardrails/service.py` — Input length limits, prompt-injection checks, secret redaction, RBAC tool permission checks, and step-limit enforcement.
- `agents/registry.py` — Extensible `AgentRegistry` defining the 7 planned agents (`shopping-agent`, `order-agent`, `support-agent`, `return-agent`, `refund-agent`, `product-agent`, `supervisor-agent`), all honestly marked `status="planned"` / `operational=False`.
- `graphs/foundation.py` — `FoundationalOrchestrator` with `validate_input` → conditional routing → `route_intent` / `END`, runnable with `langgraph` or its deterministic async fallback.
- `observability/logger.py` — Structured `structlog` telemetry capturing correlation/execution IDs, duration, and outcome without logging secrets.
- `execution.py` — `AgentExecutionService` coordinating registry lookup, readiness enforcement, guardrails, orchestration, and observability.
- `router.py` — RBAC-protected (`admin`, `support_agent`) `/api/v1/admin/ai/*` foundation endpoints (`/health`, `/agents`, `/agents/{agent_id}`, `/agents/{agent_id}/readiness`).
- `tools/`, `memory/`, `rag/`, `embeddings/`, `evaluation/` — Interface packages reserved for Phase 7.x implementations.

## Environment Variables

- `GROQ_API_KEY` (`SecretStr | None`, backend-only)
- `GROQ_DEFAULT_MODEL` (default: `llama-3.3-70b-versatile`)
- `GROQ_FAST_MODEL` (default: `llama-3.1-8b-instant`)
- `GROQ_TIMEOUT_SECONDS` (default: `30`)
- `GROQ_MAX_RETRIES` (default: `2`, range `0..5`)
- `GROQ_MAX_TOKENS` (default: `512`, range `1..8192`)
- `GROQ_TEMPERATURE` (default: `0.2`, range `0.0..2.0`)

## Production Groq LLM Service (Phase 7.1)

- **Reusable Client & Lifespan**: `app/main.py` initializes `application.state.groq_service` and calls `await groq_service.aclose()` during FastAPI shutdown.
- **Retry Policy**: Bounded exponential backoff (`0.5s * 2^attempt`, capped at `8s`, respecting `Retry-After`) on `429`, `TimeoutError`, `ConnectionError`, and `5xx` errors. Never retries `400`, `401`/`403`, or `LLMResponseValidationError`.
- **Streaming**: `GroqLLMService.stream()` yields incremental chunks without retrying partially completed streams and closes stream resources in `finally`.
- **Example Usage**:
```python
from app.ai.llm.groq_client import GroqLLMService

llm = GroqLLMService(settings)
response = await llm.generate(
    system_prompt="You are a concise support assistant.",
    user_message="Where is my order?",
    correlation_id=request_id,
)
```

## Prompt Management & Structured Outputs (Phase 7.2)

- **Templates (`app/ai/prompts/templates.py`)**: Versioned `PromptTemplateSpec` entries across `general`, `intent_detection`, `shopping` (`planned`), `orders` (`planned`), `support`, `returns_refunds` (`planned`), and `supervisor`. Every system prompt embeds `SAFETY_PREAMBLE` treating customer text as untrusted input.
- **Registry (`app/ai/prompts/registry.py`)**: `PromptRegistry` indexes prompts by `(prompt_id, version)`, enforces required/extra variable validation via `render()`, logs safe metadata (`prompt_id`, `prompt_version`), and provides `to_langchain_prompt()` as a single-source-of-truth adapter.
- **Structured Output Schemas (`app/ai/prompts/schemas.py`)**: Strict Pydantic v2 models (`extra="forbid"`, `0.0 <= confidence <= 1.0`, bounded lengths, registered-agent validation) validated through `validate_structured_output()`.
- **Example Usage**:
```python
from app.ai.prompts.registry import default_prompt_registry
from app.ai.prompts.schemas import IntentDetectionOutput, validate_structured_output

rendered = default_prompt_registry.render("intent_detection", {"user_message": "Where is ORD-1?"})
raw = await llm.generate(messages=rendered.messages)
intent = validate_structured_output(IntentDetectionOutput, raw.content)
```

## Intent Detection, Entity Extraction & Routing (Phase 7.3)

```mermaid
flowchart LR
    Start([START]) --> Val["Input Validation (Guardrails)"]
    Val -->|Blocked| Block["handle_blocked -> Supervisor"]
    Val -->|Allowed| Intent["Intent Detection (Rules + Groq)"]
    Intent --> Ent["Entity Extraction (Unverified DB Flag)"]
    Ent --> Policy["Routing Policy (Confidence + RBAC + Registry)"]
    Policy --> End([END: RoutingDecision])
```

- **Taxonomy (`app/ai/routing/taxonomy.py`)**: `CustomerIntent` covers 25 intents across Shopping, Orders, Returns/Refunds, Support, and Other, paired with `ConfidencePolicy` (`high_confidence=0.75`, `clarification_threshold=0.45`).
- **Entity Extraction (`app/ai/routing/entities.py`)**: Extracts `order_number`, `product_id`, `quantity`, `product_name`, etc. with `verified=False` until checked against backend services.
- **API Endpoint**: `POST /api/v1/admin/ai/routing/analyze` (requires `admin` or `support_agent` role) returns `RoutingDecision` without executing business actions.
- **Example Routing Decisions**:
  - `"Find wireless headphones"` → `product_search` → `shopping-agent`
  - `"Track order ORD-500"` → `delivery_tracking` (`order_number="ORD-500"`) → `order-agent`
  - `"Where is my order?"` → `order_status_inquiry` (`missing_information=["order_number"]`) → `requires_clarification=True`
  - `"This service is terrible"` → `complaint` → `support-agent` (`requires_human_intervention=True`)

## Supervisor Agent & Multi-Agent Orchestration (Phase 7.4)

```mermaid
flowchart LR
    Start([START]) --> Route["node_route (Phase 7.3)"]
    Route -->|clarify| Clarify["node_clarify -> END"]
    Route -->|escalate| Esc["node_escalate -> END"]
    Route -->|dispatch| Dispatch["node_dispatch_agent"]
    Dispatch -->|handoff| Dispatch
    Dispatch -->|aggregate| Agg["node_aggregate -> END"]
    Dispatch -->|awaiting_approval / escalated| End([END])
```

- **Specialized Agent Interface (`app/ai/agents/base.py`)**: `SpecializedAgent` protocol with `SpecializedAgentRequest` and `SpecializedAgentResult`, decoupled via `SpecializedAgentHandlerRegistry`.
- **Handoff & Limits (`app/ai/orchestration/policies.py`)**: `OrchestrationLimits` (`max_transitions=6`, `max_graph_steps=12`, `max_handoffs=2`, `overall_timeout_seconds=30.0`, `per_agent_timeout_seconds=12.0`, `max_retries=1`) and `validate_handoff()` preventing circular loops, unauthorized transfers, and excessive depth.
- **Result Aggregation (`app/ai/orchestration/aggregator.py`)**: Validates `SpecializedAgentResult` schemas and merges responses while preserving `source_references`.
- **API Endpoint**: `POST /api/v1/admin/ai/orchestrate` (requires `admin` or `support_agent` role).

## Shopping Agent (Phase 7.5)

```mermaid
flowchart LR
    Start([START]) --> Extract["Extract Preferences & Merge Memory"]
    Extract -->|Underspecified| Clarify["Clarification Prompt -> END"]
    Extract -->|Sufficient| Tools["Catalog Tools (Search / Compare / Availability)"]
    Tools --> Rank["Deterministic Recommendation Engine -> END"]
```

- **Tools (`app/ai/agents/shopping/tools.py`)**: `BackendShoppingTools` wraps `ProductService`, `CategoryService`, and `InventoryService` (read-only, paginated, zero raw SQL).
- **Ranking (`app/ai/agents/shopping/ranking.py`)**: Deterministic `RankingWeights` (`budget_match=0.35`, `availability=0.25`, `rating=0.20`, `feature_match=0.20`); in-stock products always outrank unavailable items.
- **Comparison (`app/ai/agents/shopping/comparison.py`)**: Normalizes attributes across verified `ProductResponse` records and marks missing metadata as `"Unavailable"`.
- **Supervisor Registration**: `register_shopping_agent()` wires `ShoppingAgent` into `AgentRegistry` and `SpecializedAgentHandlerRegistry`.

## Order Agent (Phase 7.6)

```mermaid
flowchart LR
    Start([START]) --> Auth["Verify Authenticated Customer UUID"]
    Auth -->|Invalid| Esc["Escalate (Unauthorized)"]
    Auth -->|Missing Order Ref| Clarify["Clarification Prompt -> END"]
    Auth -->|Order Ref Present| Lookup["Order + Ownership + Shipment + Payment -> END"]
```

- **Tools (`app/ai/agents/order/tools.py`)**: `BackendOrderTools` wraps `OrderService`, `ShippingService`, and `PaymentService`, enforcing `user_id` ownership from trusted auth context (never from LLM output).
- **Capabilities**: Order status/details, shipment & tracking events, payment status summary, and cancellation guidance (no cancellations or refunds are executed).
- **Supervisor Registration**: `register_order_agent()` registers `OrderAgent` into `AgentRegistry` and `SpecializedAgentHandlerRegistry`.

## Support Agent (Phase 7.7)

```mermaid
flowchart LR
    Start([START]) --> Understand["Classify Issue & Verify Customer UUID"]
    Understand -->|General Q| Done["Policy Guidance -> END"]
    Understand -->|Delivery + Order Ref| Handoff["Handoff -> Order Agent"]
    Understand -->|Complaint / Ticket / Human| Tools["SupportToolsPort -> END / Escalate"]
```

- **Taxonomy (`app/ai/agents/support/taxonomy.py`)**: `SupportIssueCategory` classifies `damaged_product`, `missing_item`, `incorrect_item`, `payment_problem`, `delivery_problem`, `account_problem`, `product_problem`, `website_problem`, `refund_problem`, `general_question`, and `other`.
- **Tools (`app/ai/agents/support/tools.py`)**: Defines `SupportToolsPort` (`create_support_ticket` with `idempotency_key`, `get_support_ticket`, `get_customer_tickets`, `add_customer_reply`, `create_escalation`) and `UnavailableSupportTools` until the backend support ticket module is implemented.
- **Supervisor Registration**: `register_support_agent()` registers `SupportAgent` into `AgentRegistry` and `SpecializedAgentHandlerRegistry`.

## Phase 7.8: Return Agent (`app/ai/agents/returns/`)

> **Package Naming Note**: The module is located at `app/ai/agents/returns/` (plural) rather than `app/ai/agents/return/` because `return` is a Python reserved keyword and cannot be imported as a package name. This also matches the domain module `app/modules/returns/`.

`ReturnAgent` implements a LangGraph `StateGraph(ReturnAgentState)` registered via `register_return_agent` under `agent_id="return-agent"`:

```mermaid
flowchart LR
    U[node_understand_and_validate] --> C[Clarify: order_number / return_reason]
    U --> H[Handoff: refund-agent]
    U --> E[Escalate: Dispute / Exception / Unauthorized]
    U --> T[node_execute_return_tool]
    T --> R[node_format_response]
```

### Key Capabilities & Business Rules
- **Tools Port (`ReturnToolsPort`)**: `get_return_policy`, `check_return_eligibility`, `submit_return_request`, `get_customer_returns`, and `get_return_by_reference` wrap `ReturnService`, `OrderService`, `ReturnRepository`, and `ShippingRepository` with strict customer ownership checks (`user_id`).
- **Eligibility & Submission**: Evaluates delivery status, return window, and remaining returnable item quantities; asks for clarification when `order_number` or `return_reason` is missing; supports `idempotency_key` to prevent duplicate return submissions.
- **Governance & Boundaries**: Never approves/rejects returns, never initiates refunds (hands off refund questions to `refund-agent`), and escalates policy disputes/exceptions to human support.

## Phase 7.9: Refund Agent (`app/ai/agents/refund/`)

`RefundAgent` implements a LangGraph `StateGraph(RefundAgentState)` registered via `register_refund_agent` under `agent_id="refund-agent"`:

```mermaid
flowchart LR
    U[node_understand_and_validate] --> C[Clarify: order_number]
    U --> H[Handoff: return-agent / order-agent]
    U --> E[Escalate: Dispute / Exception / Unauthorized]
    U --> T[node_execute_refund_tool]
    T --> A[HITL: needs_approval]
    T --> F[Escalate: provider_refund_failed]
```

### Key Capabilities & Business Rules
- **Tools Port (`RefundToolsPort`)**: `get_refund_policy`, `check_refund_eligibility`, `create_refund_approval_request`, `get_customer_refunds`, and `get_refund_by_reference` wrap `OrderService`, `PaymentRepository`, `RefundRepository`, `ReturnRepository`, and `calculate_return_refund` with strict customer ownership checks (`user_id`).
- **Backend-Authoritative Math**: All refundable amounts, prior refunded amounts, and remaining balances use backend `Decimal` calculations (`calculate_return_refund` / `quantize_money`), never LLM arithmetic.
- **Human-in-the-Loop Approval & Execution Safeguard**: `RefundService.issue_refund_for_return` is an admin-only operation requiring `ReturnStatus.APPROVED_FOR_REFUND`. `RefundAgent` never executes money movement directly from conversational text; eligible refund requests create an idempotent approval request (`status="needs_approval"`, `requires_approval=True`) so `SupervisorOrchestrator` transitions to `awaiting_approval`.
- **Tracking & Escalation**: Displays verified refund status (`pending`, `processing`, `succeeded`, `failed`, `cancelled`) without exposing secrets or inventing bank timelines, and escalates failed provider refunds (`RefundStatus.FAILED`) or amount/eligibility disputes to human support.

## Phase 8.0: Product Knowledge Agent (`app/ai/agents/product/`)

`ProductAgent` implements a read-only LangGraph `StateGraph(ProductAgentState)` registered via `register_product_agent` under `agent_id="product-agent"`:

```mermaid
flowchart LR
    U[node_understand_and_validate] --> C[Clarify: product_identifier / product_ids]
    U --> H[Handoff: shopping-agent / order-agent / support-agent]
    U --> E[Escalate: Prompt Injection / Unauthorized]
    U --> T[node_execute_product_tool]
    T --> K[Structured Catalog + Inventory + Reviews + RAG]
```

### Source-of-Truth & RAG Integration
- **Authoritative Structured Services**: `ProductService` (`active_only=True`) is authoritative for descriptions, specifications, and pricing (`sale_price` vs `base_price`); `InventoryService` is authoritative for live stock; `ReviewService` (`list_public_reviews`, `get_product_rating_summary`) is authoritative for approved, visible reviews without private reviewer PII.
- **RAG Interface (`KnowledgeRetrieverPort`)**: `backend/app/ai/agents/product/knowledge.py` defines `KnowledgeRetrieverPort`, `NullKnowledgeRetriever`, and `sanitize_retrieved_documents` (enforcing `is_published=True`, `visibility="public"`, product metadata filtering, and prompt-injection removal while preserving `source_references`).
- **Missing Infrastructure Gap**: `app/ai/rag/` and `app/ai/embeddings/` currently contain only placeholder interfaces without a populated pgvector document table/indexing pipeline; `NullKnowledgeRetriever` abstains honestly until pgvector RAG indexing is implemented.

## Phase 8.1: RAG Knowledge Base Ingestion Pipeline (`app/ai/rag/` & `app/ai/embeddings/`)

The RAG ingestion pipeline stores raw document bytes outside PostgreSQL (`DocumentStoragePort` / `LocalDocumentStorage`), tracks lifecycle and versioning in PostgreSQL (`knowledge_documents`), and indexes normalized chunks with `Vector(384)` embeddings in `knowledge_chunks` (pgvector HNSW cosine index).

```mermaid
flowchart LR
    API["Admin RAG API (/api/v1/admin/ai/knowledge/*)"] --> Val["validate_upload_file + LocalDocumentStorage"]
    Val --> DB1["knowledge_documents (uploaded -> pending)"]
    DB1 --> Celery["Celery: rag.ingest_document"]
    Celery --> Ext["extract_document_text (TXT/MD/HTML/PDF/DOCX)"]
    Ext --> Chunk["chunk_document_text (heading/paragraph/sentence)"]
    Chunk --> Emb["EmbeddingService (dim=384)"]
    Emb --> Vec["pgvector knowledge_chunks (active_version)"]
```

### Supported Formats, Governance & Production Gaps
- **Supported Formats**: `.txt`, `.md`, `.html` (script/style stripped via `HTMLParser`), `.pdf` (optional `pypdf`; **no OCR** for scanned PDFs), and `.docx` (optional `python-docx`).
- **Versioning & Rollback Safety**: Reprocessing increments `version`; if indexing fails, `processing_status` becomes `failed` while `active_version` and previous valid chunks remain intact.
- **Embeddings**: `EmbeddingService` enforces dimension matching (`384`) and batching. Groq is **never** used for embeddings; `SentenceTransformerEmbeddingProvider` requires installing the optional `sentence-transformers` dependency (not installed in base environment), and `DeterministicFakeEmbeddingProvider` is used for offline unit tests.
- **RBAC**: Knowledge upload/reprocess/archive/delete endpoints require `admin` role; listing/status inspection allows `admin` or `support_agent`. Internal `storage_ref` paths are never exposed in API responses.

## Phase 8.2: RAG Retrieval Engine (`app/ai/rag/`)

The retrieval engine provides grounded, RBAC-scoped evidence for AI agents and `POST /api/v1/knowledge/search`:

```mermaid
flowchart LR
    Q["preprocess_query"] --> Cache{"RetrievalCache (Redis)"}
    Cache -- Hit --> Out["RetrievalResponse (evidence + citations)"]
    Cache -- Miss --> Sem["pgvector Cosine Search (threshold >= 0.25)"]
    Cache -- Miss --> Kw["PostgreSQL FTS (plainto_tsquery + ts_rank_cd)"]
    Sem --> RRF["ReciprocalRankFusion (k=60)"]
    Kw --> RRF
    RRF --> Rerank["LexicalOverlapReranker (fallback)"]
    Rerank --> Ctx["ContextAssembler (dedup + char budget)"]
    Ctx --> Out
```

### Key Retrieval & Governance Rules
- **Server-Side Authorization**: `access_scope` (`public` vs `internal`), `is_published=True`, `processing_status="indexed"`, `active_version == document_version`, and `product_id` filters are enforced at the PostgreSQL query layer. Customers can never query `internal` documents.
- **Reranking Limitation**: `LexicalOverlapReranker` (`reranker_used="lexical_overlap_fallback"`) provides deterministic query-term/heading overlap reranking without adding heavyweight cross-encoder dependencies.
- **Caching**: `RetrievalCache` keys include normalized query, strategy, filters, `access_scope`, `embedding_model`, `top_k`, and a Redis `rag:cache:epoch` counter, degrading gracefully if Redis is unavailable.
- **Product Agent Integration**: `RagRetrievalKnowledgeAdapter` implements `KnowledgeRetrieverPort` for `ProductAgent`.

## Phase 8.3: RAG Agent Integration & Grounded Responses (`app/ai/rag/grounding.py`)

`GroundedAnswerService` provides a shared, bounded grounding workflow across `ProductAgent`, `SupportAgent`, `ShoppingAgent`, `ReturnAgent`, and `RefundAgent`:

```mermaid
flowchart LR
    Agent["Specialized Agent"] --> Facts["Authoritative Backend Services"]
    Agent --> Ret["Phase 8.2 RagRetrievalService"]
    Facts --> Ground["GroundedAnswerService"]
    Ret --> Ground
    Ground --> Suff["evaluate_evidence_sufficiency"]
    Suff -- Missing ID --> Clarify["clarification_required=True"]
    Suff -- Conflict / Injection --> Esc["escalation_required=True"]
    Suff -- Insufficient --> Abs["abstained=True"]
    Suff -- Sufficient --> Groq["GroqLLMService + GROUNDED_ANSWER_PROMPT"]
    Groq --> Cit["validate_citations (reject fabricated refs)"]
```

### Source-of-Truth Matrix & Safeguards
- **Structured Authority (`AUTHORITATIVE_SOURCE_MATRIX`)**: Live pricing/descriptions (`ProductService`), live stock (`InventoryService`), order/shipment status (`OrderService`/`ShippingService`), return eligibility (`ReturnService`), and refund amounts/status (`RefundService`/`PaymentRepository`) always take precedence over RAG documents.
- **Citation Validation**: `validate_citations` rejects any `cited_source_refs` not present in supplied `EvidenceItem`s, triggering abstention (`fabricated_citation_rejected`) rather than returning unverified claims.
- **Prompt Registry**: `GROUNDED_ANSWER_PROMPT` (`prompt_id="grounded_rag_answer"`, `version="1.0.0"`) enforces untrusted-document handling and abstention rules.

## Phase 8.4: Conversation Memory System (`app/ai/memory/`)

The conversation memory system provides customer-isolated, privacy-governed context across active and returning sessions:

- **Short-Term Memory (`ShortTermMemoryStore`)**: Redis-backed active turn buffer (`ai:mem:st:{user_id}:{conversation_id}`, bounded TTL & message cap) with graceful fallback when Redis is unavailable.
- **Conversation Summary Memory (`ai_conversation_summaries`)**: Versioned compact summaries of topics, resolved/pending issues, and referenced IDs.
- **Long-Term & Episodic Memory (`ai_customer_memories`)**: Customer-isolated preferences, product requirements, and unresolved issue references with optional `Vector(384)` embeddings, TTL expiration (`expires_at`), deduplication, and singular-preference supersession.
- **Privacy & Safety (`privacy.py`)**: Blocks passwords, JWT/Bearer tokens, API keys, payment card numbers, SSNs, and prompt-injection patterns; enforces explicit consent for `LONG_TERM` preferences.
- **Lifecycle & Background Jobs**: `MemoryService` supports `load_context`, `record_turn`, `correct_memory`, and `delete_customer_memory` (clearing PostgreSQL + Redis cache); `summarize_and_extract_memory_task` runs idempotent background extraction via Celery.
- **Supervisor Integration**: `SupervisorOrchestrator` optionally accepts `memory_service` to load bounded context before routing and record completed turns.

## Phase 8.5: Agent Tool Registry & MCP Integration (`app/ai/tools/` & `app/ai/mcp/`)

- **Central Tool Registry (`CentralToolRegistry`)**: Registers typed `ToolDefinition`s with Pydantic input/output schemas, `allowed_agents`, `required_permissions`, `risk_level` (`read_only`, `reversible_write`, `sensitive_write`, `financial_irreversible`), `requires_approval`, `timeout_seconds`, and `idempotent` flags.
- **Tool Execution Engine (`ToolExecutionEngine`)**: Enforces agent allowlists, RBAC permissions, strict schema validation, `ToolApprovalStore` HITL verification (SHA-256 request-fingerprint bound), idempotency deduplication, bounded read-only retries, and `ToolAuditRecord` logging.
- **MCP Server & Client (`McpServer`, `McpClient`)**: Exposes only approved, authenticated tools (never raw SQL, shell, or filesystem); `McpClient` enforces trusted server allowlists, per-server tool allowlists, timeouts, and graceful failure handling.

## Phase 8.6: Agent Evaluation & Testing Framework (`app/ai/evaluation/`)

- **Versioned Synthetic Datasets (`datasets.py`)**: `intent_classification`, `entity_extraction`, `agent_routing`, and `safety_and_security` (`v1.0.0`, synthetic fixtures only, no real customer PII).
- **Deterministic Evaluators & Metrics (`evaluators.py`, `runner.py`)**: Classification accuracy/precision/recall/F1 + confusion matrix, entity exact match, RAG `Recall@K` / `Precision@K` / `MRR` / `NDCG`, citation validity, abstention accuracy, and zero-tolerance critical security failure detection (optional `GroqJudgeEvaluator` for subjective clarity/relevance only).
- **Regression & CI (`regression.py`, `reports.py`, `cli.py`, `.github/workflows/ai-evaluation.yml`)**: Compares baseline vs current reports, blocks on critical security violations or threshold drops, renders JSON & Markdown reports, and runs offline in GitHub Actions without production API keys.

## Phase 8.7: AI Observability & Distributed Tracing (`app/ai/observability/` & `monitoring/`)

- **Distributed Tracing (`tracing.py`)**: `AITracer` uses `contextvars.ContextVar` for async-safe parent-child span nesting across `supervisor`, `agent`, `langgraph`, `groq`, `rag`, `tool`, `memory`, and `approval` components, plus `extract_celery_trace_headers` / `bind_celery_trace_context` for Celery propagation. Telemetry exporter failures are caught and never block customer requests.
- **Bounded-Cardinality Prometheus Metrics (`metrics.py`)**: Registers agent, Groq LLM, RAG, tool/MCP, and evaluation counters/histograms without unbounded IDs (`user_id`, `order_id`, `conversation_id`, raw queries).
- **Token Usage & Configurable Cost (`usage.py`)**: `TokenUsageTracker` aggregates per-agent and per-conversation token counts (leaving missing counts as `None`) and calculates estimated USD cost only from explicitly configured `ModelPricingRate` entries.
- **Privacy & Redaction (`redaction.py`)**: `redact_attributes` and `redact_text` strip API keys, tokens, passwords, card numbers, SSNs, and raw prompt/completion fields.
- **Monitoring Artifacts**: Starter Prometheus alert rules in `monitoring/prometheus/ai-alerts.yml` (starter thresholds requiring tuning) and Grafana dashboard in `monitoring/grafana/dashboards/ai-platform-overview.json`.

## Phase 8.8: AI Guardrails & Security Hardening (`app/ai/guardrails/`)

- **Layered Prompt-Injection Defense (`injection.py`)**: `assess_prompt_injection` scores multi-word adversarial intent signals (instruction override, prompt extraction, auth bypass, role hijack, cross-customer probes) without blocking legitimate questions containing words like `"ignore"` or `"system"`. `build_safe_prompt_messages` isolates privileged system prompts from `<untrusted_customer_message>`, `<untrusted_conversation_memory>`, and `<untrusted_retrieved_evidence>` blocks.
- **PII & Secret Redaction (`pii.py`)**: `PIIRedactor` masks auth tokens, passwords, payment cards, SSNs, emails, and phone numbers before logging/telemetry (regex-based limitations documented; does not replace authorization).
- **Fail-Closed Output & Policy Enforcement (`policy.py`)**: `validate_agent_output` blocks system-prompt leaks, credential leaks, fabricated citations, and unconfirmed financial/business claims. `BusinessPolicyEnforcer` enforces fail-closed customer ownership, handoff identity preservation, and human-approval checks.
- **MCP & Security Events (`events.py`, `mcp/client.py`)**: `McpClient` sanitizes MCP string outputs as untrusted data and records `suspicious_mcp_response` events via `SecurityEventRecorder`.

## Phase 8.9: Human-in-the-Loop & Approval Workflow (`app/ai/approvals/`)

- **Persistent Approval & Checkpoint Tables (`ai_approval_requests`, `ai_approval_history`)**: Stores risk-classified approval requests, SHA-256 `request_fingerprint`s, LangGraph `thread_id` + `checkpoint_state`, and immutable state-transition history.
- **State Machine (`HITLApprovalStatus`)**: Enforces valid transitions across `pending`, `assigned`, `approved`, `rejected`, `changes_requested`, `expired`, `cancelled`, `executing`, `completed`, and `execution_failed`, preventing duplicate decisions or double execution.
- **Risk-Based Policy Engine (`ApprovalPolicyEngine`)**: Evaluates `read_only`, `reversible_write`, `sensitive_write`, and `financial_irreversible` policies from configurable `ApprovalPolicyConfig` (no hardcoded thresholds, no LLM policy overrides).
- **RBAC Queue APIs (`/api/v1/approvals/*`)**: Exposes `list`, `get`, `assign`, `approve`, `reject`, `request-changes`, `cancel`, and `history` protected by `admin` / `support_agent` RBAC (prohibiting self-approval and LLM auto-approval).
- **Execution Safety (`execute_approved`, `resume_workflow_by_thread`)**: Revalidates status, expiry, payload fingerprint, and backend business eligibility before executing exactly once.

## Phase 9.0: Production Backend API Integration (`app/ai/orchestration/runtime.py`)

- **Unified Runtime Factory (`build_supervisor_orchestrator`, `build_tool_execution_engine`)**: Wires all 6 operational specialized agents (`shopping-agent`, `product-agent`, `order-agent`, `return-agent`, `refund-agent`, `support-agent`), `MemoryService`, `GuardrailService`, optional `RagRetrievalService` + `GroundedAnswerService`, `CentralToolRegistry`, and persistent `HITLApprovalService` to the request `AsyncSession`.
- **Orchestration Endpoint (`POST /api/v1/ai/orchestrate`)**: Authenticated customer endpoint routing through `SupervisorOrchestrator.run` with trusted `current_user.id` and `X-Request-ID` correlation.
- **API Inventory Integrated**: Auth (`/api/v1/auth/*`), Catalog/Inventory (`/api/v1/products/*`, `/api/v1/categories/*`, `/api/v1/inventory/*`), Cart/Wishlist (`/api/v1/cart/*`, `/api/v1/wishlist/*`), Orders/Payments/Shipping (`/api/v1/orders/*`, `/api/v1/payments/*`, `/api/v1/shipments/*`), Returns/Refunds/Reviews (`/api/v1/returns/*`, `/api/v1/refunds/*`, `/api/v1/reviews/*`), AI & Memory (`/api/v1/ai/*`, `/api/v1/ai/memory/*`), RAG (`/api/v1/admin/ai/knowledge/*`, `/api/v1/knowledge/search`), HITL (`/api/v1/approvals/*`), and Prometheus (`/metrics`).

## Testing

```bash
cd backend
./.venv/bin/python -m pytest tests/unit/test_ai_foundation.py tests/unit/test_groq_llm_service.py tests/unit/test_prompts_and_schemas.py tests/unit/test_intent_routing.py tests/unit/test_supervisor_orchestration.py tests/unit/test_shopping_agent.py tests/unit/test_order_agent.py tests/unit/test_support_agent.py tests/unit/test_return_agent.py tests/unit/test_refund_agent.py tests/unit/test_product_agent.py tests/unit/test_rag_ingestion.py tests/unit/test_rag_retrieval.py tests/unit/test_rag_grounding.py tests/unit/test_conversation_memory.py tests/unit/test_tool_registry_and_mcp.py tests/unit/test_evaluation_framework.py tests/unit/test_observability_and_tracing.py tests/unit/test_guardrails_security.py tests/unit/test_hitl_approvals.py tests/unit/test_completed_integrations.py tests/unit/test_phase9_e2e_integration.py tests/unit/test_phase9_security_audit.py
./.venv/bin/python -m ruff check app/ai app/modules/ai/router.py app/main.py app/core/config.py app/middleware/request_context.py tests/unit/test_phase9_security_audit.py
./.venv/bin/python -m mypy app/ai app/modules/ai/router.py
```
