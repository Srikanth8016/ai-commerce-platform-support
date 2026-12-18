# System Architecture

> **Status:** Phase 0 — Architectural Blueprint (Planned System Design). Only the repository directory skeleton, configuration templates, and documentation exist today; runtime services, database connections, authentication, AI agents, and UI applications are planned for Phases 1–4.

---

## 1. Executive Overview

The **AI Commerce & Customer Support Platform** is a production-oriented e-commerce and Agentic AI system designed as a **modular monolith** backend serving **three independent web applications**:

1. **Customer Shopping Application (`apps/customer-web`)** — Storefront for browsing, semantic/hybrid search, cart & wishlist management, checkout, order tracking, returns, reviews, and an embedded AI shopping and customer support assistant.
2. **Admin Management Application (`apps/admin-web`)** — Internal operations portal for catalog management, inventory control, order fulfillment, shipments, returns/refunds approval, customer records, support triage, and business analytics.
3. **Agentic AI Console (`apps/agent-console`)** — Dedicated human-in-the-loop (HITL) and AI operations workspace for live support escalation handling, autonomous workflow approvals, LangGraph execution trace inspection, RAG grounding verification, and tool audit logs.

---

## 2. High-Level Component Architecture

```mermaid
flowchart TB
    subgraph Clients["Frontend Applications (React + TypeScript + Vite)"]
        CW["customer-web (Storefront & AI Assistant)"]
        AW["admin-web (Operations & Analytics)"]
        AC["agent-console (HITL Support & AI Ops)"]
    end

    subgraph Edge["API & Middleware Layer (FastAPI)"]
        MW["Middleware: Auth, Rate Limit, Request ID, Error Handler, Prometheus"]
        API["Versioned REST & Streaming APIs (/api/v1)"]
    end

    subgraph Backend["Modular Monolith Backend (Python / FastAPI)"]
        subgraph Commerce["Core Commerce Modules (app/modules/*)"]
            M1["auth & users"]
            M2["products, categories, inventory"]
            M3["cart, wishlist, orders, payments"]
            M4["shipments, returns, refunds"]
            M5["reviews, customers, support, analytics"]
        end

        subgraph AI["Agentic AI Orchestration (app/ai/*)"]
            LG["LangGraph Workflows & Specialized Agents"]
            RAG["RAG Engine (pgvector + Sentence Transformers)"]
            TOOLS["Validated Domain Tools & MCP Adapters"]
            LLM["Groq API Client (Exclusive LLM Provider)"]
        end
    end

    subgraph Async["Background Processing"]
        CEL["Celery Workers (Emails, Indexing, Embeddings, Webhooks, Analytics)"]
    end

    subgraph Data["Data & Telemetry Infrastructure"]
        PG[("PostgreSQL 16 + pgvector")]
        RED[("Redis (Cache, Locks, Sessions, Celery Broker)")]
        PROM["Prometheus & Grafana"]
    end

    CW -->|HTTPS / SSE| MW
    AW -->|HTTPS| MW
    AC -->|HTTPS / SSE| MW
    MW --> API
    API --> Commerce
    API --> AI
    TOOLS -->|Service Layer Calls| Commerce
    LG --> LLM
    LG --> RAG
    LG --> TOOLS
    LLM -->|HTTPS API| GROQ["External: Groq Cloud API"]
    Commerce --> PG
    Commerce --> RED
    RAG --> PG
    CEL --> PG
    CEL --> RED
    CEL --> RAG
    MW --> PROM
```

---

## 3. Architectural Principles

### 3.1 Modular Monolith Over Microservices
- All 16 e-commerce domain modules and the AI orchestration layer live in a single deployable Python backend (`backend/app/`), avoiding distributed transaction complexity, network serialization overhead, and premature multi-repo operational burden.
- Domain boundaries are enforced structurally via module packages (`app/modules/<domain>/`) and Python interface boundaries. Modules communicate through explicit **service interfaces** or **domain events**, never by directly importing another module's SQLAlchemy ORM models or repositories.

### 3.2 Logical Separation of Core Commerce and AI Orchestration
- `app/modules/` owns deterministic system-of-record operations (pricing, inventory reservations, order state machines, payment records, refunds).
- `app/ai/` owns non-deterministic reasoning, LangGraph state graphs, prompt templates, RAG retrieval, MCP adapters, and Groq API calls.
- AI agents **never** mutate database tables directly; all read/write actions pass through validated `app/ai/tools/` wrappers that invoke core domain services with strict schema validation, authorization checks, and audit logging.

### 3.3 Exclusive Cloud LLM Inference via Groq
- **Groq API** is the sole LLM provider for both local development and production (`GROQ_API_KEY` stored strictly server-side).
- No local LLM inference engine (such as Ollama) is installed, required, or supported.
- Dense text embeddings are generated using `sentence-transformers` and stored in PostgreSQL `pgvector`.

---

## 4. Communication Patterns

| Interaction | Pattern | Transport / Mechanism | Notes |
| :--- | :--- | :--- | :--- |
| Frontend -> Backend | Synchronous Request/Response | HTTPS JSON (`/api/v1/...`) | Validated via Pydantic schemas |
| Frontend <-> AI Chat / Console | Streaming Responses | Server-Sent Events (SSE) or WebSockets (planned Phase 3) | Token & tool-status streaming from LangGraph |
| API Router -> Domain Service | In-process Async Call | Python `async def` + Dependency Injection | Zero business logic in routers |
| AI Agent -> Domain Data | Tool / MCP Invocation | `app/ai/tools/` & `app/ai/mcp/` -> Domain Services | Enforces RBAC, ownership, and idempotency |
| Backend -> Celery Worker | Asynchronous Task Queue | Redis broker (`CELERY_BROKER_URL`) | Embedding generation, email notifications, order/analytics rollups |
| Backend -> PostgreSQL / pgvector | Async Connection Pool | SQLAlchemy 2.0 Async + `asyncpg` | Managed transactions per unit of work |
| Monitoring | Pull Metrics + Structured Logs | `/metrics` endpoint -> Prometheus -> Grafana | JSON structured logs via `structlog` |

---

## 5. Security & Trust Boundaries

1. **Zero Frontend Secrets**: `GROQ_API_KEY`, `DATABASE_URL`, `REDIS_URL`, and `SECRET_KEY` exist only in backend runtime environment variables. Frontend apps only receive public configuration (`VITE_API_BASE_URL`).
2. **Role-Based Access Control (RBAC)** *(Planned Phase 1–2)*: Distinct scopes for `customer`, `support_agent`, and `admin` across `customer-web`, `agent-console`, and `admin-web`.
3. **AI Guardrails & Human Approvals** *(Planned Phase 3)*:
   - Customer-facing agents are scoped strictly to the authenticated customer's own orders, cart, and returns.
   - Sensitive autonomous state changes (e.g., issuing refunds above threshold, overriding order status) require explicit confirmation or human approval in `agent-console`.

---

## 6. Current vs. Planned Implementation Status

| Component | Phase 0 (Current) | Planned Phases |
| :--- | :--- | :--- |
| Directory & Package Skeleton | Created | Populated incrementally (Phases 1–4) |
| Backend Core (`config`, `database`, `redis`, `celery`) | Empty package stubs | Implemented in Phase 1 |
| Database & Migrations (`pgvector`, schemas) | Design documented (`database-design.md`) | Alembic + SQLAlchemy models (Phases 1–3) |
| 16 Commerce Domain Modules | Empty package stubs | Models, schemas, repos, services, routes (Phases 1–2) |
| AI Orchestration (`app/ai/`) | Package stubs + design (`ai-architecture.md`) | Groq client, RAG, tools, LangGraph, MCP (Phase 3) |
| 3 Frontend Applications | Empty directory placeholders | Vite + React + TS + shadcn/ui apps (Phases 2–3) |
| CI/CD & Monitoring Configs | Directory placeholders + Compose template | GitHub Actions, Prometheus/Grafana configs (Phases 1 & 4) |
