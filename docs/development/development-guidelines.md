# Development Guidelines

> **Status:** Phase 1 — Backend Foundation Guidelines Active (Ubuntu 24.04 LTS / WSL2). Automated CI workflows will be wired in Phase 2/4.

---

## 1. Core Engineering Principles

1. **Modular Boundaries First:** Keep HTTP routing (`api/v1` / `router.py`), business logic (`service.py`), data access (`repository.py`), and schemas (`schemas.py`) strictly separated. Never put business logic inside FastAPI route handlers.
2. **Small, Focused Modules:** Avoid monolithic files mixing unrelated responsibilities. Split cohesive services, hooks, and UI components cleanly.
3. **Zero Hardcoded Secrets:** Never commit `.env` files, `GROQ_API_KEY`, database passwords, or JWT secrets. Load all configuration from environment variables via Pydantic `BaseSettings` on the backend and `VITE_*` public vars on the frontend.
4. **AI Isolation:** Keep all Groq, LangChain, LangGraph, RAG, and MCP logic in `backend/app/ai/`. AI tools must call domain services—never raw SQL or another module's ORM internals.
5. **Groq Only:** Do not add Ollama or local LLM dependencies anywhere in code, Dockerfiles, or CI.

---

## 2. Backend Standards (Python 3.12 / FastAPI)

- **Python Version:** 3.12 with full type hints on all functions, methods, and return types (`mypy` strict mode configured in `backend/pyproject.toml`).
- **Dependency Groups (`backend/pyproject.toml`):** Keep runtime core dependencies separate from `[project.optional-dependencies].dev` and `[project.optional-dependencies].ai` so PyTorch / Sentence Transformers are only installed when needed in Phase 3+.
- **Async Everywhere Appropriate:** Use `async def` for FastAPI routes, SQLAlchemy `AsyncSession` database queries, HTTPX calls, and Redis operations. CPU-bound batch tasks (like Sentence Transformer embedding generation) run inside Celery workers.
- **Validation:** All external inputs and outputs use Pydantic v2 models (`ConfigDict(strict=False, from_attributes=True)` as appropriate).
- **Formatting & Linting:** `ruff` (`line-length = 100`, rules `E, F, I, UP, B, SIM`) and `mypy`.
- **Error Handling & Logging:**
  - Raise typed domain exceptions from `service.py`; let centralized FastAPI exception handlers map them to consistent JSON error responses with `request_id`.
  - Log structured JSON events with `structlog`, including `request_id` and `user_id` where available, never logging PII secrets or credentials.
- **Database Migrations (Alembic Workflow):**
  - `backend/alembic/env.py` runs async migrations against `Base.metadata` (`app/core/base.py`) using `Settings.DATABASE_URL`.
  - Apply migrations (from `backend/`): `./.venv/bin/python -m alembic upgrade head`
  - Generate a new migration: `./.venv/bin/python -m alembic revision --autogenerate -m "describe_change"`
  - Always inspect generated `upgrade()` and `downgrade()` functions before committing; never edit production tables manually.

---

## 3. Frontend Standards (React / TypeScript / Vite)

- **Strict TypeScript:** Enable `"strict": true`, `"noUnusedLocals": true`, `"noUnusedParameters": true`. Avoid `any` (use `unknown` + narrowing or generated API types).
- **UI & Styling:** Use Tailwind CSS utility classes and `shadcn/ui` accessible primitives. Keep feature components small and composable.
- **Data Fetching:** Use TanStack Query for all server communication; never duplicate server state into global stores unnecessarily.
- **Routing:** Use React Router with route-level code splitting (`React.lazy`) for admin and heavy console views.
- **Security:** Never reference `GROQ_API_KEY` or backend-only environment variables in frontend code. Treat all rendered user/AI content safely (no unsanitized `dangerouslySetInnerHTML`).

---

## 4. Testing Standards

| Scope | Tooling | Expectations |
| :--- | :--- | :--- |
| Backend Unit | `pytest` | Test domain logic, state transitions, edge cases, and LangGraph routing with mocked repos/Groq |
| Backend Integration | `pytest` + `httpx` | Test API routes, validation, RBAC, and DB/pgvector queries against test Postgres + Redis |
| Frontend Unit | `vitest` | Test utilities, custom hooks, state logic, and key interactive components |
| End-to-End | `playwright` | Verify critical storefront, admin, and agent-console flows across browser and API |

- New features or bug fixes must include meaningful automated tests.
- Never disable or weaken assertions to make failing tests pass.
- **Running Backend Tests Locally (Ubuntu 24.04, from `backend/`):**
  - Unit tests (no external services required): `./.venv/bin/python -m pytest -m "not integration"`
  - Integration tests (requires `docker.exe compose up -d` / `docker compose up -d` and `alembic upgrade head`): `./.venv/bin/python -m pytest -m integration`
- **Admin Provisioning (Manual CLI, from `backend/`):**
  - `./.venv/bin/python -m app.scripts.provision_admin` (reads `ADMIN_*` env vars or prompts interactively; never commit admin credentials).

---

## 5. Git & Pull Request Conventions (Ubuntu 24.04)

- **Branch Naming:** `feat/<scope>-<short-description>`, `fix/<scope>-<short-description>`, `docs/<description>`, `chore/<description>`.
- **Commit Messages:** Conventional Commits (`feat(orders): add inventory reservation on checkout`, `docs(ai): document RAG chunking strategy`).
- **Pre-Merge Checklist (run inside `backend/`):**
  - `./.venv/bin/python -m ruff check .` and `./.venv/bin/python -m mypy app` pass cleanly
  - `./.venv/bin/python -m pytest` passes
  - Frontend `tsc --noEmit`, lint, and `vitest` pass
  - Alembic migrations verified (`upgrade head` and `downgrade` tested)
  - No `.env` or secret material staged
