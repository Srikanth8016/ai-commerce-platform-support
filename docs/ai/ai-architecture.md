# Agentic AI Architecture

> **Status:** Phase 0 — AI & RAG Blueprint. Package directories under `backend/app/ai/` are created; LLM integration, RAG indexing, LangGraph workflows, tools, and MCP adapters are planned for Phase 3.

---

## 1. Design Principles & Constraints

1. **Groq API Only:** All LLM inference in local development and production uses the **Groq API** via `groq` / `langchain-groq`. Ollama and local LLM runtimes are explicitly excluded.
2. **Backend-Only Credentials:** `GROQ_API_KEY` is read exclusively by `backend/app/ai/llm/` from server environment variables and is never sent to or bundled in any frontend app.
3. **Separation from Core Commerce:** AI code lives in `backend/app/ai/` and interacts with business domains (`backend/app/modules/`) strictly through validated domain tools (`app/ai/tools/`) and MCP interfaces (`app/ai/mcp/`) that call domain service layers.
4. **Deterministic Guardrails:** Financial, inventory, and order-mutation rules remain enforced by domain services—not by LLM prompts alone.

---

## 2. Package Responsibilities (`backend/app/ai/`)

| Package | Responsibility (Planned Phase 3) |
| :--- | :--- |
| `llm/` | Groq client factory, model routing (fast 8B for intent/triage vs. 70B for complex reasoning), timeouts, retries, token/latency metrics |
| `agents/` | Specialized agent definitions (Shopping Advisor, Order & Shipment Specialist, Returns & Policy Specialist, Triage/Router) |
| `graphs/` | LangGraph `StateGraph` definitions, conditional edges, persistent state checkpointing, and human-in-the-loop (HITL) interrupts |
| `rag/` | Hybrid retrieval (BM25/trigram + `pgvector` cosine search), metadata filtering, re-ranking, and citation packaging |
| `embeddings/` | Sentence Transformers wrapper (`all-MiniLM-L6-v2`, 384d), batch chunk embedding for Celery workers, and query embedding |
| `tools/` | Pydantic-validated read/write tools wrapping core commerce services with user authorization and audit logging |
| `mcp/` | Model Context Protocol (MCP) server/client wrappers exposing commerce catalog, order, and knowledge resources cleanly |
| `prompts/` | Version-controlled system and task prompt templates with explicit output schemas and injection-hardening |

---

## 3. Multi-Agent LangGraph Orchestration

```mermaid
flowchart TD
    IN["Customer Query / Support Event"] --> TRIAGE["Triage & Intent Supervisor (Groq)"]
    TRIAGE -->|Product Discovery| SHOP["Shopping & Catalog Agent"]
    TRIAGE -->|Order / Delivery| ORD["Order & Shipment Agent"]
    TRIAGE -->|Returns / Refunds / Policy| RET["Returns & Policy Agent"]
    TRIAGE -->|Complex / Frustrated / High-Risk| ESC["Escalate to Human (agent-console)"]

    SHOP --> RAG_PROD["RAG: pgvector Product + Review Search"]
    ORD --> TOOL_ORD["Tools: get_order, track_shipment"]
    RET --> RAG_POL["RAG: Policy Docs (pgvector)"]
    RET --> TOOL_RET["Tools: check_return_eligibility, create_rma"]

    TOOL_RET -->|Exceeds Auto-Approval Threshold| ESC
    SHOP --> RESP["Grounded Response + Citations"]
    ORD --> RESP
    RET --> RESP
```

### Routing & Model Tiering
- **Triage / Classification (`GROQ_FAST_MODEL`)**: Fast intent routing, sentiment/frustration detection, and guardrails checks.
- **Reasoning & Tool-Calling (`GROQ_DEFAULT_MODEL`)**: Multi-step tool orchestration, grounded synthesis, and policy reasoning.

---

## 4. Retrieval-Augmented Generation (RAG) Pipeline

### 4.1 Ingestion & Indexing (Asynchronous via Celery)
1. Product updates or knowledge-base policy uploads trigger a Celery task (`app/workers/`).
2. Text is normalized and split into overlapping semantic chunks (for policies/FAQs) or canonical product profiles (title, brand, category, attributes, top review summaries).
3. `app/ai/embeddings/` computes 384-dimensional vectors via `sentence-transformers`.
4. Vectors and `content_hash` are upserted into `product_embeddings` and `knowledge_chunks` in PostgreSQL `pgvector`.

### 4.2 Retrieval & Grounding
1. User queries are embedded on-demand via `app/ai/embeddings/`.
2. `app/ai/rag/` executes **hybrid retrieval** in PostgreSQL: SQL metadata filters (`is_active = true`, `category_id`, `available_qty > 0`) + `pgvector` cosine similarity + keyword/trigram boost.
3. Retrieved chunks include source IDs and titles so every AI answer can surface verifiable citations in `customer-web` and `agent-console`.

---

## 5. Tools & Model Context Protocol (MCP)

- **Validated Domain Tools (`app/ai/tools/`)**:
  - Read tools: `search_products`, `get_product_details`, `get_customer_orders`, `get_shipment_tracking`, `get_return_policy`.
  - Controlled write tools: `add_to_cart`, `initiate_return_request` (requires confirmed intent & ownership verification), `escalate_to_human`.
- **MCP Integration (`app/ai/mcp/`)**:
  - Exposes structured commerce resources (`commerce://products/{id}`, `commerce://orders/{number}`, `commerce://policies/{slug}`) and tools over MCP schemas, decoupling agent reasoning from internal Python module layout and allowing inspection in `agent-console`.

---

## 6. Human-in-the-Loop (HITL), Safety & Observability

1. **Prompt Injection & Data Isolation:** User messages are strictly separated from system instructions; every tool receives the authenticated `customer_id` from FastAPI session context (never trusted from LLM arguments alone).
2. **Automatic Escalation & Approval Triggers:**
   - Explicit customer request for a human agent
   - Repeated tool failure or low RAG retrieval confidence
   - High-value refund disputes or autonomous workflow actions exceeding policy thresholds
3. **Agent Console Visibility (`apps/agent-console`):**
   - When escalated or paused for approval, the full LangGraph conversation state, tool call inputs/outputs, and RAG citations appear in `agent-console` so a human agent can approve, reject, or take over seamlessly.
4. **Metrics (Prometheus + Grafana):** Track Groq request latency, token consumption, tool success/error rates, RAG retrieval latency, and AI resolution vs. escalation rate.
