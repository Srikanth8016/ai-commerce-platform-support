# Project Roadmap

> **Current Position:** **Phase 3.8 (Product Reviews & Ratings) Implemented** (pending manual migration & test verification on Ubuntu). Support, analytics, AI agents, and frontend UIs follow next.

---

## Phase Overview

```mermaid
flowchart LR
    P0["Phase 0: Foundation & Docs (Done)"] --> P1["Phase 1: Backend Foundation & Infra (Implemented)"]
    P1 --> P2["Phase 2: Auth, Commerce Domains & Web Apps"]
    P2 --> P3["Phase 3: Agentic AI, RAG, MCP & Console"]
    P3 --> P4["Phase 4: Observability, Hardening & CI/CD"]
```

---

## Phase 0 — Repository Initialization & Architecture *(Current — Completed)*
- [x] Initialize modular monolith directory tree (`apps/`, `backend/`, `infrastructure/`, `docs/`, `.github/`)
- [x] Create `backend/pyproject.toml`, `README.md`, `.gitignore`, `.env.example`, and `docker-compose.yml` template
- [x] Author foundational system, ADR, backend, frontend, database, AI, guidelines, and roadmap documentation

---

## Phase 1 — Backend Foundation & Infrastructure *(Implemented — Pending Manual Verification)*
- **Goals:** Operational FastAPI runtime, async PostgreSQL + `pgvector`, Redis/Celery plumbing, structured logging, health/readiness endpoints, and unit/integration test harness.
- **Completed Artifacts:**
  - [x] `app/core/`: Typed `Settings`, `structlog` JSON logging with secret redaction, centralized exception handlers, SQLAlchemy `Base` & async `DatabaseManager`, async `RedisManager`
  - [x] `app/middleware/` & `app/api/v1/`: `RequestContextMiddleware` (`X-Request-ID`) and `/api/v1/health` + `/api/v1/ready` endpoints
  - [x] `alembic/`: Async Alembic setup + initial reversible `pgvector` extension migration
  - [x] `app/infrastructure/celery_app.py` & `app/workers/`: Isolated Celery configuration and minimal `ping_worker` task
  - [x] `tests/`: Unit tests (mocked/overridden) and integration tests for live PostgreSQL + Redis
- **Next Verification (Manual on Ubuntu 24.04):** Run `pytest`, `ruff`, `mypy`, `alembic upgrade head`, and `uvicorn` / `celery` verification.

---

## Phase 2 — Auth, E-Commerce Core Modules & Frontend Storefront/Admin *(Planned)*
- **Goals:** Authentication/RBAC, full transactional e-commerce workflows, and React/Vite apps for customers and admins.
- **Deliverables:**
  - **Auth & Users (`auth`, `users`):** Registration, login, JWT access/refresh tokens, RBAC dependencies
  - **Backend Commerce Modules:** `categories`, `products`, `inventory`, `customers`, `cart`, `wishlist`, `orders`, `payments` (idempotency), `shipments`, `returns`, `refunds`, `reviews`, `analytics`
  - **Customer Web (`apps/customer-web`):** Vite + React + TS + Tailwind + shadcn/ui + TanStack Query + React Router storefront
  - **Admin Web (`apps/admin-web`):** Catalog/inventory CRUD, order fulfillment, return/refund review, analytics dashboard
  - **Testing:** Unit & integration suites per module; Vitest + initial Playwright storefront checkout E2E
- **Exit Criteria:** End-to-end customer purchase, shipment update, and return/refund lifecycle verified against PostgreSQL.

---

## Phase 3 — Agentic AI, RAG, MCP & Agent Console *(Planned)*
- **Goals:** Production Groq-powered multi-agent shopping & customer support system with HITL console and human approvals.
- **Deliverables:**
  - `app/ai/llm/`: Groq API client integration (`GROQ_DEFAULT_MODEL`, `GROQ_FAST_MODEL`)
  - `app/ai/embeddings/` & `app/workers/`: Sentence Transformers indexing pipeline into `pgvector` (`product_embeddings`, `knowledge_chunks`)
  - `app/ai/rag/`: Hybrid product and support-policy retrieval with citations
  - `app/ai/tools/` & `app/ai/mcp/`: Validated read/write commerce tools and MCP server/client adapters
  - `app/ai/graphs/` & `app/ai/agents/`: LangGraph multi-agent orchestration with SSE streaming and HITL approval interrupts
  - `app/modules/support/`: Ticket lifecycle, message threads, escalation queue APIs
  - `apps/agent-console`: Live escalation queue, human takeover & approval UI, LangGraph trace & RAG citation inspector
  - Embedded AI assistant widget inside `apps/customer-web`
- **Exit Criteria:** Customer AI assistant answers grounded product/policy questions, executes authorized tools, and seamlessly escalates/pauses for human approval in `agent-console`.

---

## Phase 4 — Observability, Security Hardening & CI/CD *(Planned)*
- **Goals:** Full telemetry, load/reliability hardening, CI/CD, and deployment readiness.
- **Deliverables:**
  - `infrastructure/docker/` & `.github/workflows/`: Production Dockerfiles and GitHub Actions CI/CD pipelines
  - Prometheus metrics (`/metrics` for HTTP, Celery, Groq latency/tokens, RAG hit rate) & Grafana dashboards (`infrastructure/monitoring/`)
  - Rate limiting via Redis, security headers, CORS tightening, secret scanning in CI
  - Full Playwright E2E regression suite across all 3 apps and deployment manifests (`infrastructure/deployment/`, `docs/api/`)
- **Exit Criteria:** All quality gates, observability dashboards, and E2E suites pass in CI.
