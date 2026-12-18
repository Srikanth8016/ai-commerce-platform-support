# Agentic AI Console (`apps/agent-console`)

## Architecture
- **Stack**: React 19, TypeScript, Vite (port `5175`), Tailwind CSS v4, React Router, TanStack Query, Axios, React Hook Form + Zod, Lucide React, Sonner, Vitest + React Testing Library.
- **API Client** (`src/lib/api-client.ts`): Reuses `InMemoryTokenStore` (no refresh tokens in `localStorage`), automatic 401 token refresh queue, and `X-Request-ID` correlation headers.

## Authentication & RBAC
- Authenticates against `/api/v1/auth/login`, `/api/v1/auth/me`, `/api/v1/auth/refresh`, `/api/v1/auth/logout`, and `/api/v1/auth/logout-all`.
- `ConsoleProtectedRoute` grants access to `admin` and `support_agent` roles (or `admin:dashboard:read` / `support:ticket:read` permissions) and renders `403 — Access Forbidden` for `customer` accounts.

## Phase 6.1 — Agent Registry & Agent Details
- `/agents` ([agents-page.tsx](file:///c:/Users/srika/ai-commerce-platform/apps/agent-console/src/features/agents/pages/agents-page.tsx)):
  - Displays live backend AI runtime status from `GET /api/v1/ai/status` (`available`, `model`) with a Refresh Registry button.
  - Lists the 7 planned architecture agents (`Shopping Agent`, `Order Agent`, `Support Agent`, `Return Agent`, `Refund Agent`, `Product Agent`, `Supervisor Agent`) clearly marked `Planned`, with search, agent-type filter, and status filter.
- `/agents/:agentId` ([agent-detail-page.tsx](file:///c:/Users/srika/ai-commerce-platform/apps/agent-console/src/features/agents/pages/agent-detail-page.tsx)):
  - Tabbed detail view (`Overview`, `Capabilities`, `Tools`, `Execution History`, `Configuration`).
  - Configuration is strictly read-only (never exposes API keys or system prompts) and documents missing backend mutation/registry endpoints (`/api/v1/admin/ai/agents`, `/api/v1/admin/ai/tools`, `/api/v1/admin/ai/executions`).

## Phase 6.2 — Conversation Monitoring & Timeline
- **API & Hooks**:
  - [conversations-api.ts](file:///c:/Users/srika/ai-commerce-platform/apps/agent-console/src/features/conversations/api/conversations-api.ts) and [use-conversations.ts](file:///c:/Users/srika/ai-commerce-platform/apps/agent-console/src/features/conversations/hooks/use-conversations.ts) integrate `GET /api/v1/ai/conversations` and `GET /api/v1/ai/conversations/{conversation_id}` without loading full transcripts in the directory list.
- `/conversations` ([conversations-page.tsx](file:///c:/Users/srika/ai-commerce-platform/apps/agent-console/src/features/conversations/pages/conversations-page.tsx)):
  - Displays `ConversationKpiCards` (live count for the authenticated user's own sessions; honest `Unavailable` state for lifecycle/escalation metrics not returned by the backend).
  - Searchable, filterable (status, agent, escalation, date range), sortable, paginated directory with loading, empty, and error/retry states.
- `/conversations/:conversationId` ([conversation-detail-page.tsx](file:///c:/Users/srika/ai-commerce-platform/apps/agent-console/src/features/conversations/pages/conversation-detail-page.tsx)):
  - Renders Conversation Header, `MessageTimeline` (with speaker differentiation for `Customer`, `AI Agent`, `Human Support Agent`, and `System Event`, in-conversation search, and speaker filter), `AgentActivityTimeline`, `AgentHandoffFlow`, and read-only `HumanInterventionCard`.
- **Privacy & Missing Backend Capabilities**:
  - Never exposes API keys, secrets, internal system prompts, or chain-of-thought, and never stores conversation transcripts in `localStorage`.
  - Cross-customer supervisor listing (`GET /api/v1/admin/ai/conversations`), cross-customer detail (`GET /api/v1/admin/ai/conversations/{conversation_id}`), LangGraph orchestration event streams, and handoff/escalation queues are not yet exposed by the backend and are surfaced as explicit empty/pending states.

## Phase 6.3 — Tool Execution Monitoring & Trace Viewer
- **API & Hooks**:
  - [executions-api.ts](file:///c:/Users/srika/ai-commerce-platform/apps/agent-console/src/features/executions/api/executions-api.ts) and [use-executions.ts](file:///c:/Users/srika/ai-commerce-platform/apps/agent-console/src/features/executions/hooks/use-executions.ts) integrate `GET /api/v1/admin/ai/executions` and `GET /api/v1/admin/ai/executions/{execution_id}` and gracefully degrade to an explicit `Endpoint Pending` state when the backend returns `404`/`405`/`501`.
- `/executions` ([executions-page.tsx](file:///c:/Users/srika/ai-commerce-platform/apps/agent-console/src/features/executions/pages/executions-page.tsx)):
  - Displays `ExecutionKpiCards`, server-side pagination, search, filters (tool, agent, status, conversation ID, failure-only, date range), sorting, and loading/empty/error-retry states.
- `/executions/:executionId` ([execution-detail-page.tsx](file:///c:/Users/srika/ai-commerce-platform/apps/agent-console/src/features/executions/pages/execution-detail-page.tsx)):
  - Renders Execution Summary, Input/Output `JsonPayloadViewer` with collapsible nested nodes and copy functionality, `ExecutionTraceViewer`, `FailureInvestigationCard`, and read-only `ToolRegistryCard`.
- **Sensitive-Data Masking & RBAC**:
  - [mask-sensitive-data.ts](file:///c:/Users/srika/ai-commerce-platform/apps/agent-console/src/features/executions/utils/mask-sensitive-data.ts) recursively redacts sensitive keys (`password`, `secret`, `token`, `api_key`, `authorization`, `email`, `phone`, `address`, etc.) and `Bearer` / key prefixes before rendering or copying.
  - Diagnostic stack traces in `FailureInvestigationCard` are restricted to `admin` / `admin:dashboard:read` users.
- **Missing Backend Capabilities**:
  - `GET /api/v1/admin/ai/executions`, `GET /api/v1/admin/ai/executions/{execution_id}`, `GET /api/v1/admin/ai/tools`, and LangGraph tool trace persistence are not yet exposed by the backend.

## Phase 6.4 — Human-in-the-Loop Approval Center
- **API & Hooks**:
  - [approvals-api.ts](file:///c:/Users/srika/ai-commerce-platform/apps/agent-console/src/features/approvals/api/approvals-api.ts) and [use-approvals.ts](file:///c:/Users/srika/ai-commerce-platform/apps/agent-console/src/features/approvals/hooks/use-approvals.ts) integrate `GET /api/v1/admin/ai/approvals`, `GET /api/v1/admin/ai/approvals/{approval_id}`, `GET /api/v1/admin/ai/approvals/history`, and `POST /api/v1/admin/ai/approvals/{approval_id}/decision` with graceful `Endpoint Pending` fallback on `404`/`405`/`501`.
- `/approvals` ([approvals-page.tsx](file:///c:/Users/srika/ai-commerce-platform/apps/agent-console/src/features/approvals/pages/approvals-page.tsx)):
  - Displays `ApprovalKpiCards`, server-side pagination, search, filters (status, action type, agent, priority, date range), sorting, and accessible status/priority badges.
- `/approvals/:approvalId` ([approval-detail-page.tsx](file:///c:/Users/srika/ai-commerce-platform/apps/agent-console/src/features/approvals/pages/approval-detail-page.tsx)):
  - Displays Request Information, Business Context & masked Supporting Evidence, Proposed Action vs separate Execution Status, and `ApprovalDecisionPanel` (confirmation dialog on approve, mandatory reason on reject, expired request guard, `409 Conflict` handling, and RBAC/self-approval checks).
- `/approvals/history` ([approval-history-page.tsx](file:///c:/Users/srika/ai-commerce-platform/apps/agent-console/src/features/approvals/pages/approval-history-page.tsx)):
  - Immutable read-only audit history with links to related executions and conversations.
- **Missing Backend Capabilities**:
  - `/api/v1/admin/ai/approvals*` endpoints are not yet exposed in `backend/app/api/v1/router.py`; no approvals are simulated on the frontend.

## Phase 6.5 — Escalation Management & Supervisor Workflows
- **API & Hooks**:
  - [escalations-api.ts](file:///c:/Users/srika/ai-commerce-platform/apps/agent-console/src/features/escalations/api/escalations-api.ts) and [use-escalations.ts](file:///c:/Users/srika/ai-commerce-platform/apps/agent-console/src/features/escalations/hooks/use-escalations.ts) integrate `GET /api/v1/admin/ai/escalations`, `GET /api/v1/admin/ai/escalations/{escalation_id}`, `GET /api/v1/admin/ai/escalations/agents`, and assignment/transition/resolution mutations with graceful `Endpoint Pending` fallback on `404`/`405`/`501`.
- `/escalations` ([escalations-page.tsx](file:///c:/Users/srika/ai-commerce-platform/apps/agent-console/src/features/escalations/pages/escalations-page.tsx)):
  - Displays `EscalationKpiCards` (including Agent Workload when provided), Supervisor quick-view tabs (`All`, `Unassigned`, `High / Critical`, `Waiting for Action`, `Recently Resolved`), server-side pagination, search, and filters.
- `/escalations/:escalationId` ([escalation-detail-page.tsx](file:///c:/Users/srika/ai-commerce-platform/apps/agent-console/src/features/escalations/pages/escalation-detail-page.tsx)):
  - Displays Customer Context, AI Context (kept separate from human resolution), `EscalationTimeline`, `EscalationWorkflowPanel` (agent assignment/reassignment, backend-allowed handoff transitions with reopen confirmation, and human resolution recording), plus navigation links to `/conversations/:id`, `/executions/:id`, and `/approvals/:id`.
- **RBAC & Missing Backend Capabilities**:
  - Assignment, handoff transitions, and resolution recording require `support:ticket:respond`, `admin:dashboard:read`, or `admin` role.
  - `/api/v1/admin/ai/escalations*` endpoints are not yet exposed in `backend/app/api/v1/router.py`.

## Phase 6.6 — Audit Logs & Governance Monitoring
- **API & Hooks**:
  - [audit-api.ts](file:///c:/Users/srika/ai-commerce-platform/apps/agent-console/src/features/audit-logs/api/audit-api.ts) and [use-audit-logs.ts](file:///c:/Users/srika/ai-commerce-platform/apps/agent-console/src/features/audit-logs/hooks/use-audit-logs.ts) integrate `GET /api/v1/admin/ai/audit-logs` and `GET /api/v1/admin/ai/audit-logs/{event_id}` with graceful `Endpoint Pending` fallback on `404`/`405`/`501`.
- `/audit-logs` ([audit-logs-page.tsx](file:///c:/Users/srika/ai-commerce-platform/apps/agent-console/src/features/audit-logs/pages/audit-logs-page.tsx)):
  - Displays `AuditKpiCards`, Governance Monitoring tabs (`All Events`, `Agent Actions`, `Approval Required`, `Denied by Auth`, `Failed Tools`, `Approval Decisions`, `Human Overrides`, `Escalations`), server-side pagination, search, filters, and current-page sanitized CSV export ([export-audit-csv.ts](file:///c:/Users/srika/ai-commerce-platform/apps/agent-console/src/features/audit-logs/utils/export-audit-csv.ts)).
- `/audit-logs/:eventId` ([audit-event-detail-page.tsx](file:///c:/Users/srika/ai-commerce-platform/apps/agent-console/src/features/audit-logs/pages/audit-event-detail-page.tsx)):
  - Strictly read-only event inspection, masked `JsonPayloadViewer` metadata, explicit distinction between `Requested`, `Approved (Not Executed)`, `Executed`, `Failed`, `Rejected`, and `Denied`, plus cross-module navigation to `/conversations/:id`, `/executions/:id`, `/approvals/:id`, and `/escalations/:id`.
- **Missing Backend Capabilities**:
  - `/api/v1/admin/ai/audit-logs*` endpoints are not yet exposed in `backend/app/api/v1/router.py`.

## Phase 6.7 — Settings & System Health Monitoring
- `/settings` ([settings-page.tsx](file:///c:/Users/srika/ai-commerce-platform/apps/agent-console/src/features/settings/pages/settings-page.tsx)):
  - **System Health Grid** ([system-health-grid.tsx](file:///c:/Users/srika/ai-commerce-platform/apps/agent-console/src/features/settings/components/system-health-grid.tsx)): Monitors `Backend API` (`GET /api/v1/health`), `PostgreSQL` & `Redis` (`GET /api/v1/ready`), and `AI Provider (Groq)` (`GET /api/v1/ai/status` — explicitly labelled `Configured (No Live Probe)`), while marking Celery workers, Agent orchestration, Vector search, and Embedding services as `Monitoring Unavailable`.
  - **Provider & Infrastructure** ([provider-infrastructure-card.tsx](file:///c:/Users/srika/ai-commerce-platform/apps/agent-console/src/features/settings/components/provider-infrastructure-card.tsx)): Displays provider name, model ID, configuration status, and last checked timestamp without exposing API keys or secrets.
  - **Operational Settings** ([operational-settings-card.tsx](file:///c:/Users/srika/ai-commerce-platform/apps/agent-console/src/features/settings/components/operational-settings-card.tsx)): Strictly read-only, gated by `admin` / `admin:dashboard:read`, and documents missing `/api/v1/admin/ai/settings` endpoints.
  - **System Activity** ([system-activity-card.tsx](file:///c:/Users/srika/ai-commerce-platform/apps/agent-console/src/features/settings/components/system-activity-card.tsx)): Integrates recent audit events with a link to `/audit-logs`.
