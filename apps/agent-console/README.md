# Agentic AI Console (`apps/agent-console`)

Production-oriented React 19 + TypeScript console for monitoring AI agents, inspecting conversations, auditing tool executions, governing human-in-the-loop approvals, managing escalations, and checking system health.

## Architecture & Modules (Phases 6.0–6.8)

- **Foundation & Auth (6.0)**: In-memory JWT token store (`InMemoryTokenStore`), automatic 401 refresh queue, `X-Request-ID` correlation headers, `ConsoleErrorBoundary`, and `ConsoleProtectedRoute` RBAC guard.
- **Agent Registry (6.1)**: `/agents` and `/agents/:agentId` displaying live `GET /api/v1/ai/status` and planned multi-agent specifications with read-only configuration.
- **Conversation Monitoring (6.2)**: `/conversations` and `/conversations/:conversationId` integrating `GET /api/v1/ai/conversations` and `GET /api/v1/ai/conversations/{conversation_id}`, speaker-differentiated message timeline, and honest pending states for LangGraph orchestration/handoff telemetry.
- **Tool Execution Monitoring (6.3)**: `/executions` and `/executions/:executionId` with server-paginated filters, structured collapsible `JsonPayloadViewer`, recursive sensitive-data masking (`maskSensitivePayload`), trace viewer, and failure diagnostics.
- **Human Approval Center (6.4)**: `/approvals`, `/approvals/:approvalId`, and `/approvals/history` with confirmation dialogs, required rejection reasons, expiration/409 conflict handling, and RBAC decision gating.
- **Escalation Management (6.5)**: `/escalations` and `/escalations/:escalationId` with supervisor quick-view tabs, human agent assignment, backend-allowed handoff transitions, and resolution recording.
- **Audit Logs & Governance (6.6)**: `/audit-logs` and `/audit-logs/:eventId` with read-only explorer, governance tabs, masked metadata, and sanitized current-page CSV export.
- **Settings & System Health (6.7)**: `/settings` displaying live Backend API, PostgreSQL, Redis, and Groq provider configuration status, read-only operational settings notice, and recent system activity.

## Environment Variables

| Variable | Default | Description |
| --- | --- | --- |
| `VITE_API_BASE_URL` | `http://localhost:8001/api/v1` | Backend FastAPI v1 base URL |
| `VITE_CONSOLE_APP_NAME` | `AI Agentic Console` | Header/sidebar application title |
| `VITE_ENVIRONMENT` | `development` | Environment badge label |

Never place API keys or secrets in `VITE_*` variables.

## Authentication & RBAC

- Authenticates via `/api/v1/auth/login`, `/api/v1/auth/me`, `/api/v1/auth/refresh`, `/api/v1/auth/logout`, and `/api/v1/auth/logout-all`.
- Access requires `admin` or `support_agent` role (or `admin:dashboard:read` / `support:ticket:read` permission); `customer` accounts receive `403 — Access Forbidden`.

## Backend API Dependencies

### Live Backend Endpoints
- `GET /api/v1/health`, `GET /api/v1/ready`
- `GET /api/v1/ai/status`, `GET /api/v1/ai/conversations`, `GET /api/v1/ai/conversations/{conversation_id}`
- `POST /api/v1/auth/*`, `GET /api/v1/auth/me`

### Pending Backend Endpoints (Graceful `Endpoint Pending` UI)
- `GET /api/v1/admin/ai/agents`, `GET /api/v1/admin/ai/tools`
- `GET /api/v1/admin/ai/conversations`, `GET /api/v1/admin/ai/conversations/{conversation_id}`
- `GET /api/v1/admin/ai/executions`, `GET /api/v1/admin/ai/executions/{execution_id}`
- `GET /api/v1/admin/ai/approvals*`, `POST /api/v1/admin/ai/approvals/{approval_id}/decision`
- `GET /api/v1/admin/ai/escalations*`, `POST /api/v1/admin/ai/escalations/{escalation_id}/*`
- `GET /api/v1/admin/ai/audit-logs*`
- `GET/PUT /api/v1/admin/ai/settings`

## Testing & Build

```powershell
cd apps\agent-console
npm install
npm run typecheck
npm test
npm run build
```

## Production Deployment Prerequisites

1. Configure reverse-proxy SPA fallback (`try_files $uri /index.html` or equivalent) for client-side routes.
2. Set `VITE_API_BASE_URL` to the production HTTPS API origin and configure backend CORS for the console origin.
3. Implement and enable the `/api/v1/admin/ai/*` backend endpoints to transition pending governance panels from `Endpoint Pending` to live data.
