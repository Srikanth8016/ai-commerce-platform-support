# Architecture Decision Records (ADRs)

> **Status:** Phase 0 — Baseline architectural decisions governing implementation across Phases 1–4.

---

## ADR-001: Modular Monolith Backend Architecture
- **Status:** Accepted
- **Context:** The platform covers 16 e-commerce domains plus an Agentic AI orchestration subsystem. Microservices early on would introduce distributed transactions, network latency, schema duplication, and complex local development.
- **Decision:** Build a single FastAPI modular monolith under `backend/app/` with strict package isolation between `app/modules/<domain>/` and `app/ai/`.
- **Consequences:**
  - *Positive:* ACID transactions across orders, inventory, and payments; simple local setup; fast refactoring; direct in-process async calls between AI tools and domain services.
  - *Negative:* Requires disciplined module boundary enforcement (no cross-module direct ORM/repository imports) so any future service extraction remains feasible.

## ADR-002: Groq API as the Exclusive LLM Provider (No Ollama)
- **Status:** Accepted
- **Context:** Local LLM engines (such as Ollama) require significant GPU/RAM resources on developer machines and introduce environment parity issues between local development and cloud production.
- **Decision:** Use the **Groq API** exclusively for all LLM inference in both development and production via `langchain-groq` / `groq` SDKs. Do not install or configure Ollama.
- **Consequences:**
  - *Positive:* Low-latency inference, identical model behavior across local/CI/production, lightweight developer environments, zero local GPU dependency.
  - *Negative:* Requires a valid `GROQ_API_KEY` for live AI calls (unit/integration tests mock Groq responses where appropriate) and strict backend-only secret handling.

## ADR-003: PostgreSQL 16 + pgvector as Unified Relational and Vector Store
- **Status:** Accepted
- **Context:** The platform requires transactional relational integrity (orders, inventory, payments) alongside semantic vector search for product discovery and RAG support knowledge bases.
- **Decision:** Use **PostgreSQL 16** with the **pgvector** extension as the single primary store for both relational tables and vector embeddings (`sentence-transformers`), rather than introducing a separate standalone vector database.
- **Consequences:**
  - *Positive:* Combined SQL + vector filtering in a single query (e.g., semantic product search filtered by `in_stock = true` and `category_id`), transactional consistency between product updates and embedding metadata, simpler backups and operations.
  - *Negative:* High-scale vector workloads (>10M vectors) would later require tuning HNSW indexes or dedicated read replicas.

## ADR-004: Sentence Transformers for Embedding Generation
- **Status:** Accepted
- **Context:** Groq provides fast LLM inference rather than a dedicated embedding endpoint, and embeddings should be deterministic, cost-predictable, and tightly coupled with `pgvector` dimensions.
- **Decision:** Generate dense vector embeddings in Python using **Sentence Transformers** (defaulting to `sentence-transformers/all-MiniLM-L6-v2`, 384 dimensions) executed inside Celery background workers for indexing and backend RAG services for query embedding.
- **Consequences:**
  - *Positive:* Zero external per-token embedding cost, consistent vector dimensionality, fast CPU batch indexing in Celery workers.
  - *Negative:* Worker environments must cache or bundle the Sentence Transformer model weights cleanly.

## ADR-005: LangGraph + LangChain + MCP for Agentic Orchestration
- **Status:** Accepted
- **Context:** Customer support and shopping assistance require stateful multi-turn workflows, conditional routing, tool execution, human-in-the-loop (HITL) approvals, and standardized tool/context exposure.
- **Decision:** Use **LangGraph** for stateful graph workflows and checkpointing, **LangChain** (`langchain-groq`) for standardized LLM/prompt abstractions, and **Model Context Protocol (MCP)** in `app/ai/mcp/` for structured tool/resource exposure.
- **Consequences:**
  - *Positive:* Explicit state transitions, replayable/inspectable agent traces for `agent-console`, clean HITL pause/resume patterns, interoperable MCP tool contracts.
  - *Negative:* Higher initial design rigor required to define graph state schemas and tool boundaries cleanly.

## ADR-006: Three Dedicated Frontend Applications Over One Monolithic SPA
- **Status:** Accepted
- **Context:** Storefront customers, internal commerce administrators, and AI support operators have fundamentally different workflows, security postures, bundle constraints, and UX requirements.
- **Decision:** Maintain three separate React + TypeScript + Vite applications under `apps/`: `customer-web`, `admin-web`, and `agent-console`, each built with Tailwind CSS, shadcn/ui, TanStack Query, and React Router.
- **Consequences:**
  - *Positive:* Smaller customer bundle (no admin/AI-trace tooling shipped to shoppers), isolated RBAC and deployment/CORS policies, independent UI iteration.
  - *Negative:* Shared UI primitives or API TypeScript types should later be extracted into a shared internal package or synchronized via OpenAPI codegen if duplication grows.

## ADR-007: Redis + Celery for Caching and Asynchronous Workloads
- **Status:** Accepted
- **Context:** Tasks such as embedding computation, document chunking, transactional emails, shipment webhook syncing, and analytics aggregations should not block FastAPI request latencies.
- **Decision:** Use **Redis** for caching, rate limiting, and as the **Celery** message broker/result backend.
- **Consequences:**
  - *Positive:* Keeps HTTP endpoints responsive under load and provides reliable retry/backoff semantics for external side effects.
  - *Negative:* Adds Redis and Celery worker processes to local Docker Compose and production operations.
