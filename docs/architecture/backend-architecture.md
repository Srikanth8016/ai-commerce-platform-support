# Backend Architecture

> **Status:** Phases 1–3.8 Implemented. Foundation infrastructure, Authentication/RBAC (`auth`, `users`), Catalog Management (`products`, `categories`), Inventory Management (`inventory`), Shopping Cart & Wishlist (`cart`, `wishlist`), Order Management & Checkout (`orders`), Payment Management (`payments`), Shipping & Delivery (`shipping`), Returns & Refunds (`returns`, `refunds`), and Product Reviews & Ratings (`reviews`, moderation, SQL rating aggregation) are implemented. Support/analytics and AI pipelines are planned for subsequent phases.

---

## 1. Architectural Style & Package Layout

The backend (`backend/app/`) follows a **Layered Modular Monolith** architecture using Python 3.12, FastAPI, Pydantic, SQLAlchemy Async, and Alembic.

```text
backend/app/
├── api/v1/                # Versioned HTTP routers (thin transport layer only)
├── core/                  # Settings (pydantic-settings), DB, Redis, logging, exceptions
├── middleware/            # Request correlation ID, error translation, Prometheus metrics
├── infrastructure/        # Celery app & external infrastructure adapters
├── workers/               # Celery background task definitions
├── modules/               # 16 isolated e-commerce business domain modules
└── ai/                    # Separated Agentic AI orchestration (Groq, LangGraph, RAG, MCP)
```

---

## 2. Standard Module Anatomy (Planned for Phases 1–2)

Every business module under `backend/app/modules/<domain>/` will follow a consistent internal structure:

```text
modules/<domain>/
├── __init__.py            # Public module exports (service & schemas)
├── router.py              # FastAPI APIRouter (HTTP parsing, auth dependency, response model)
├── schemas.py             # Pydantic request/response DTOs
├── models.py              # SQLAlchemy 2.x declarative ORM models
├── repository.py          # Async database queries & persistence (no business rules)
├── service.py             # Domain business logic, invariants, transaction orchestration
└── exceptions.py          # Domain-specific exceptions mapped to HTTP status codes
```

### Layer Responsibilities & Dependency Rule

```text
API Router (api/v1 & module router.py)
   │  Depends on: Schemas, Auth Dependencies, Service
   ▼
Service Layer (service.py)
   │  Owns: Business rules, validation, cross-module service calls, event emission
   ▼
Repository Layer (repository.py)
   │  Owns: SQLAlchemy Async queries, pagination, filtering, row locking
   ▼
ORM Models & Database (models.py -> PostgreSQL 16 + pgvector)
```

**Strict Rules:**
- **Zero business logic in API route handlers.** Routers parse input via Pydantic, inject dependencies (`CurrentUser`, `Service`), invoke the service, and return response DTOs.
- **No direct cross-module table access.** For example, `orders/service.py` must call `inventory/service.py` to reserve stock rather than querying `InventoryItem` directly inside `orders/repository.py`.
- **Single-responsibility files.** Split large services rather than creating multi-thousand-line files.

---

## 3. Domain Modules Breakdown

| Module | Core Responsibilities (Planned) |
| :--- | :--- |
| `auth` | Login, token issuance/refresh, password hashing, RBAC dependencies |
| `users` | Account credentials, roles (`customer`, `support_agent`, `admin`), status |
| `customers` | Customer profiles, saved addresses, preferences, support tier |
| `categories` | Hierarchical product taxonomy, slugs, category metadata |
| `products` | SKUs, variants, pricing, attributes, media references, search indexing triggers |
| `inventory` | Warehouse stock levels, soft/hard reservations during checkout, stock ledger |
| `cart` | Active shopping cart items, guest-to-user cart merge, pricing calculation |
| `wishlist` | Saved items and back-in-stock interest tracking |
| `orders` | Order lifecycle state machine (`pending` -> `paid` -> `packed` -> `shipped` -> `delivered`) |
| `payments` | Payment intents, idempotency keys, webhook verification, transaction ledger |
| `shipments` | Carrier tracking numbers, fulfillment status, delivery events |
| `returns` | Return Merchandise Authorization (RMA) requests, eligibility policy checks |
| `refunds` | Refund calculations, payment provider refund execution, audit trail |
| `reviews` | Verified-purchase product ratings, moderation, helpfulness counts |
| `support` | Support tickets, conversation threads, SLA timers, human escalation queues |
| `analytics` | Order volume, revenue, conversion, return rates, AI deflection metrics |

---

## 4. Phase 1 Foundation & Infrastructure Architecture

- **Configuration (`app/core/config.py`)**: Typed Pydantic `BaseSettings` loading root `.env` variables with `SecretStr` protection, `postgresql+asyncpg://` & Redis URL validation, production guardrails, and typed grouped views (`settings.database`, `settings.redis`, `settings.celery`, `settings.groq`).
- **Structured Logging (`app/core/logging.py`)**: JSON/console logs via `structlog` including `request_id` contextvars, with recursive redaction of sensitive keys (`password`, `secret`, `token`, `api_key`, connection URLs).
- **Centralized Error Handling (`app/core/exceptions.py`, `app/middleware/request_context.py`)**: Global FastAPI exception handlers translating `AppError` and validation errors into consistent JSON envelopes with `X-Request-ID` without leaking stack traces.
- **Async Database & `pgvector` (`app/core/base.py`, `app/core/database.py`, `backend/alembic/`)**: SQLAlchemy `Base` with `NAMING_CONVENTION`, `DatabaseManager` using `create_async_engine` (`asyncpg`, `pool_pre_ping=True`, pool sizing, transaction boundaries, `close()` on shutdown), async Alembic runner, and reversible `0001_enable_pgvector` migration.
- **Async Redis (`app/core/redis.py`)**: `RedisManager` managing `redis.asyncio.Redis.from_url`, `check_health()` via `PING`, and `aclose()` on shutdown.
- **Celery (`app/infrastructure/celery_app.py`, `app/workers/system_tasks.py`)**: Isolated Celery app using Redis broker/result backend, JSON serialization, `task_track_started=True`, soft/hard time limits, retry-friendly settings, and `ping_worker` verification task.
- **FastAPI Entrypoint & Health APIs (`app/main.py`, `app/api/v1/health.py`)**: `create_app()` with async lifespan, CORS, `RequestContextMiddleware`, `/api/v1/health` (liveness), and `/api/v1/ready` (concurrent PostgreSQL + Redis readiness returning `200` or `503`).
- **Observability (Phase 4)**: Prometheus `/metrics` and Grafana dashboards are planned for Phase 4.

---

## 5. Testing Strategy (`backend/tests/`)

- **`tests/unit/`**: Fast, isolated tests for configuration, domain services, pricing/refund calculators, LangGraph routing logic, and Pydantic validators (with mocked repositories and mocked Groq clients).
- **`tests/integration/`**: HTTPX `AsyncClient` and infrastructure tests exercising FastAPI routes against live PostgreSQL + `pgvector` and Redis containers.
- **`tests/e2e/`**: Full-stack behavioral tests verifying critical journeys (browse -> cart -> order -> AI support query -> escalation).
