# AI Commerce & Customer Support Platform

A production-oriented, modular monolith e-commerce and Agentic AI customer support platform comprising three independent React frontend applications, a FastAPI backend, PostgreSQL 16 + `pgvector`, Redis/Celery background processing, and Groq-powered LangGraph/LangChain/MCP AI orchestration.

> **Current Project Phase: Phase 4.1 (Customer Frontend Foundation & Authentication)**
>
> Backend Phases 0–3.8 and Customer Frontend Phase 4.1 (`apps/customer-web`: React 19, TypeScript, Vite, Tailwind CSS v4, TanStack Query, React Router, Axios single-flight refresh, React Hook Form + Zod, login/register/profile pages, and Vitest suite) are implemented. Storefront catalog/checkout UIs, Admin UI, Agent Console, and AI agents follow next.

---

## Applications

1. **Customer Shopping Application (`apps/customer-web`)** *(Planned)* — Storefront for product discovery, semantic/hybrid search, cart & wishlist management, checkout, order tracking, returns, reviews, and embedded AI shopping/support assistant.
2. **Admin Management Application (`apps/admin-web`)** *(Planned)* — Operations portal for catalog, inventory, orders, shipments, returns/refunds, customer management, support escalations, and business analytics.
3. **Agentic AI Console (`apps/agent-console`)** *(Planned)* — Human-in-the-loop (HITL) support & AI operations console for inspecting agent conversations, tool calls, RAG grounding, escalation queues, and approval workflows.

---

## Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React, TypeScript (strict), Vite, Tailwind CSS, shadcn/ui, TanStack Query, React Router |
| **Backend** | Python 3.12, FastAPI, Pydantic, SQLAlchemy Async, Alembic |
| **Database & Vectors** | PostgreSQL 16, `pgvector` (relational + vector storage in one primary store) |
| **Infrastructure** | Redis, Celery, Docker, Docker Compose |
| **GenAI & Agentic Stack** | **Groq API** (exclusive LLM provider; no Ollama / no local LLM), LangChain, LangGraph, Sentence Transformers, Model Context Protocol (MCP) |
| **Testing** | Pytest, HTTPX, Vitest, Playwright |
| **DevOps & Observability** | Git, GitHub, GitHub Actions, Prometheus, Grafana |

---

## Architecture Highlights

- **Modular Monolith**: Business domains (`auth`, `users`, `products`, `categories`, `inventory`, `cart`, `wishlist`, `orders`, `payments`, `shipments`, `returns`, `refunds`, `reviews`, `customers`, `support`, `analytics`) are isolated inside `backend/app/modules/` with layered separation (routes -> services -> repositories -> models/schemas).
- **Separated AI Orchestration**: All LLM clients, LangGraph state machines, RAG pipelines, Sentence Transformer embeddings, MCP adapters, and validated domain tools reside in `backend/app/ai/`, communicating with core commerce modules through explicit service/tool boundaries.
- **Security by Design**: Groq API keys (`GROQ_API_KEY`) and database credentials live exclusively in backend environment configuration and are never exposed to frontend bundles.

---

## Repository Structure

```text
ai-commerce-platform/
├── apps/
│   ├── customer-web/          # Customer storefront React + Vite app (Planned)
│   ├── admin-web/             # Admin operations React + Vite app (Planned)
│   └── agent-console/         # Human-in-the-loop AI agent console (Planned)
├── backend/
│   ├── app/
│   │   ├── api/v1/            # Versioned HTTP endpoints (Planned)
│   │   ├── core/              # Settings, DB, Redis, logging, exceptions (Planned)
│   │   ├── modules/           # 16 isolated e-commerce domain modules (Planned)
│   │   ├── ai/                # Groq LLM, agents, LangGraph, RAG, embeddings, tools, MCP, prompts (Planned)
│   │   ├── infrastructure/    # Infrastructure adapters & Celery (Planned)
│   │   ├── workers/           # Celery worker tasks (Planned)
│   │   └── middleware/        # Request tracing & error handling (Planned)
│   ├── tests/
│   │   ├── unit/
│   │   ├── integration/
│   │   └── e2e/
│   ├── alembic/               # Database schema migrations (Planned)
│   └── pyproject.toml         # Backend dependencies & tooling config
├── infrastructure/
│   ├── docker/                # Dockerfiles (Planned)
│   ├── monitoring/
│   │   ├── prometheus/        # Scrape configs (Planned)
│   │   └── grafana/           # Dashboards & provisioning (Planned)
│   └── deployment/            # Deployment manifests & scripts (Planned)
├── docs/
│   ├── architecture/          # System, backend, frontend architecture & ADRs
│   ├── database/              # Relational + pgvector schema design
│   ├── api/                   # API contracts & OpenAPI guides (Planned)
│   ├── ai/                    # Agentic AI, LangGraph, RAG & MCP architecture
│   └── development/           # Engineering guidelines & project roadmap
├── .github/workflows/         # CI/CD pipelines (Planned)
├── docker-compose.yml         # Local infrastructure compose template
├── .env.example               # Environment variables template
└── .gitignore
```

---

## Documentation

1. [System Architecture](docs/architecture/system-architecture.md)
2. [Architecture Decisions (ADRs)](docs/architecture/architecture-decisions.md)
3. [Backend Architecture](docs/architecture/backend-architecture.md)
4. [Frontend Architecture](docs/architecture/frontend-architecture.md)
5. [Database Design](docs/database/database-design.md)
6. [AI Architecture](docs/ai/ai-architecture.md)
7. [Authentication Architecture](docs/architecture/authentication-architecture.md)
8. [Authentication API Reference](docs/api/authentication-api.md)
9. [Product Catalog Architecture](docs/architecture/product-catalog-architecture.md)
10. [Product API Reference](docs/api/product-api.md)
11. [Category API Reference](docs/api/category-api.md)
12. [Inventory Architecture](docs/architecture/inventory-architecture.md)
13. [Inventory API Reference](docs/api/inventory-api.md)
14. [Cart & Wishlist Architecture](docs/architecture/cart-wishlist-architecture.md)
15. [Cart API Reference](docs/api/cart-api.md)
16. [Wishlist API Reference](docs/api/wishlist-api.md)
17. [Order Management Architecture](docs/architecture/order-management-architecture.md)
18. [Order API Reference](docs/api/order-api.md)
19. [Payment Management Architecture](docs/architecture/payment-architecture.md)
20. [Payment API Reference](docs/api/payment-api.md)
21. [Shipping & Delivery Architecture](docs/architecture/shipping-architecture.md)
22. [Shipping API Reference](docs/api/shipping-api.md)
23. [Returns & Refunds Architecture](docs/architecture/returns-refunds-architecture.md)
24. [Returns API Reference](docs/api/returns-api.md)
25. [Refunds API Reference](docs/api/refunds-api.md)
26. [Product Reviews & Ratings Architecture](docs/architecture/reviews-architecture.md)
27. [Product Reviews & Ratings API Reference](docs/api/reviews-api.md)
28. [Customer Frontend Architecture](docs/architecture/customer-frontend-architecture.md)
29. [Frontend Development Guide](docs/development/frontend-development.md)
30. [Development Guidelines](docs/development/development-guidelines.md)
10. [Project Roadmap](docs/development/project-roadmap.md)

---

## Getting Started (Ubuntu 24.04 LTS / WSL2)

### Customer Frontend (`apps/customer-web`)
```bash
cd /mnt/c/Users/srika/ai-commerce-platform/apps/customer-web
cp -n .env.example .env
npm install
npm run typecheck
npm run test
npm run dev
```

### 1. Environment & Python Virtual Environment Setup
1. Move into the project root and copy `.env.example` to `.env` (never commit `.env`):
   ```bash
   cd /mnt/c/Users/srika/ai-commerce-platform
   cp -n .env.example .env
   ```
2. Create a Python virtual environment inside `backend/` and install Phase 1 dependencies (without PyTorch / Sentence Transformers):
   ```bash
   cd /mnt/c/Users/srika/ai-commerce-platform/backend
   python3 -m venv .venv
   ./.venv/bin/python -m pip install --upgrade pip
   ./.venv/bin/python -m pip install -e ".[dev]"
   ```
   *(AI dependencies in `[project.optional-dependencies].ai` remain optional until Phase 3.)*

### 2. Start Docker Infrastructure
From the project root (using `docker` with WSL integration enabled, or `docker.exe` in WSL2):
```bash
cd /mnt/c/Users/srika/ai-commerce-platform
docker compose up -d
docker compose ps
```

### 3. Database Migrations (`pgvector` & Auth/RBAC)
Run async Alembic migrations from `backend/` once PostgreSQL is healthy:
```bash
cd /mnt/c/Users/srika/ai-commerce-platform/backend
./.venv/bin/python -m alembic upgrade head
```

### 4. Provision Initial Admin Account (Optional Manual CLI)
```bash
cd /mnt/c/Users/srika/ai-commerce-platform/backend
./.venv/bin/python -m app.scripts.provision_admin
```

### 4. Run the Backend & Celery Worker
- **FastAPI API server**:
  ```bash
  cd /mnt/c/Users/srika/ai-commerce-platform/backend
  ./.venv/bin/python -m uvicorn app.main:app --reload --port 8000
  ```
- **Health endpoints**:
  - `GET http://localhost:8000/api/v1/health` (liveness: `{"status": "ok"}`)
  - `GET http://localhost:8000/api/v1/ready` (readiness: verifies PostgreSQL and Redis)
- **Celery worker** (in a separate Ubuntu terminal):
  ```bash
  cd /mnt/c/Users/srika/ai-commerce-platform/backend
  ./.venv/bin/python -m celery -A app.infrastructure.celery_app worker --loglevel=info
  ```

### 5. Run Tests & Code Quality Checks
From `backend/`:
```bash
./.venv/bin/python -m pytest -m "not integration"
./.venv/bin/python -m pytest -m integration
./.venv/bin/python -m ruff check .
./.venv/bin/python -m mypy app
```

See [Project Roadmap](docs/development/project-roadmap.md), [Backend Architecture](docs/architecture/backend-architecture.md), and [Development Guidelines](docs/development/development-guidelines.md) for full details.
