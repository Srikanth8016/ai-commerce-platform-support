# Frontend Architecture

> **Status:** Phase 0 — Structural Blueprint. `apps/customer-web/`, `apps/admin-web/`, and `apps/agent-console/` currently contain `.gitkeep` placeholders only. Frontend scaffolding and UI implementation are planned for Phases 2–3.

---

## 1. Overview of the Three Applications

Each frontend is an independent **React + TypeScript (strict) + Vite** single-page application styled with **Tailwind CSS** and **shadcn/ui**, using **TanStack Query** for server state and **React Router** for client routing.

| Application | Path | Target Audience | Primary Capabilities (Planned) |
| :--- | :--- | :--- | :--- |
| **Customer Web** | `apps/customer-web` | Shoppers | Catalog browsing, semantic/hybrid search, product detail & reviews, cart, wishlist, checkout, order/shipment tracking, returns, embedded AI shopping & support chat |
| **Admin Web** | `apps/admin-web` | Store & Ops Admins | Product & category CRUD, inventory adjustments, order & shipment fulfillment, return/refund approvals, customer lookup, analytics dashboards |
| **Agent Console** | `apps/agent-console` | Support Agents & AI Ops | Live escalated ticket queue, customer 360 context, AI conversation takeover & human approvals (HITL), LangGraph step/tool trace inspector, RAG citation viewer |

---

## 2. Standard Frontend Application Structure (Planned)

When scaffolded in Phase 2, each application will follow a feature-oriented structure:

```text
apps/<app-name>/
├── index.html
├── package.json
├── tsconfig.json              # strict: true, noImplicitAny: true
├── vite.config.ts
├── src/
│   ├── main.tsx               # QueryClientProvider, RouterProvider, ThemeProvider
│   ├── app/                   # App shell, route definitions, auth guards
│   ├── components/
│   │   ├── ui/                # shadcn/ui base primitives
│   │   └── shared/            # App-specific reusable layouts, tables, states
│   ├── features/              # Feature slices (e.g., catalog, cart, orders, tickets)
│   │   └── <feature>/
│   │       ├── api/           # Typed API client calls & TanStack Query hooks
│   │       ├── components/    # Feature UI components
│   │       ├── hooks/         # Local feature hooks
│   │       └── types.ts       # Feature TypeScript interfaces
│   ├── lib/                   # HTTP API client, token handling, utils
│   └── styles/                # Tailwind CSS entry and design tokens
└── tests/                     # Vitest unit/component tests & Playwright E2E specs
```

---

## 3. State Management & Data Fetching

1. **Server State — TanStack Query**:
   - All API data (products, cart, orders, support threads, analytics) is managed through TanStack Query with structured query keys (`['products', filters]`, `['orders', orderId]`), optimistic updates where appropriate (e.g., cart quantity), and explicit invalidation on mutations.
2. **Client / UI State — React Context & URL State**:
   - Search filters, pagination, sorting, and active tabs live in URL search params via React Router so views are shareable and reload-safe.
   - Ephemeral UI state (modals, drawers, chat panel open/close) uses local state or lightweight React context.
3. **AI Streaming State (Planned Phase 3)**:
   - Chat and Agent Console live updates consume backend **Server-Sent Events (SSE)** streams, incrementally rendering assistant tokens and tool execution status badges without blocking the UI thread.

---

## 4. Security & Backend Communication Rules

- **Strict Secret Isolation**: Frontend code **never** stores or accesses `GROQ_API_KEY`, database credentials, or internal service tokens. All LLM calls go exclusively through the FastAPI backend (`/api/v1/ai/...`).
- **Environment Variables**: Only public Vite variables prefixed with `VITE_` (such as `VITE_API_BASE_URL`) are permitted.
- **API Contracts**: Every request and response matches backend Pydantic schemas; form inputs use strict TypeScript and schema validation.
- **Authentication Flow** *(Planned Phases 1–2)*: Role-gated routes in `admin-web` and `agent-console` redirect unauthenticated or under-privileged users cleanly.

---

## 5. Testing Strategy (Planned Phases 2–4)

- **Vitest + React Testing Library**: Unit tests for utility functions, custom hooks, form validation, and critical UI state transitions.
- **Playwright**: End-to-end browser verification covering storefront checkout flows, admin catalog updates, and agent-console escalation/approval handoffs.
