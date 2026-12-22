# Support API Reference (`/api/v1/support` & `/api/v1/admin/support`)

Base prefix: `/api/v1`

---

## Customer Endpoints (`/api/v1/support/tickets`)

All customer endpoints require an authenticated user (`Authorization: Bearer <access_token>`). Internal staff notes (`is_internal=true`) are never returned by customer endpoints.

| Method | Path | Description | Status Codes |
| :--- | :--- | :--- | :--- |
| `POST` | `/support/tickets` | Create a support ticket (idempotent via `idempotency_key`) | `201`, `401`, `409`, `422` |
| `GET` | `/support/tickets` | List owned tickets (`status`, `limit`, `offset`) | `200`, `401` |
| `GET` | `/support/tickets/{ticket_ref}` | Retrieve owned ticket by UUID or `TKT-*` number | `200`, `401`, `404` |
| `POST` | `/support/tickets/{ticket_ref}/replies` | Post a customer reply on an owned ticket | `200`, `400`, `401`, `404`, `409` |

---

## Admin & Support Agent Endpoints (`/api/v1/admin/support/tickets`)

All admin support endpoints require `admin` or `support_agent` role.

| Method | Path | Description | Status Codes |
| :--- | :--- | :--- | :--- |
| `GET` | `/admin/support/tickets/summary` | Database-backed KPI counts, status/priority distributions, avg resolution time (`date_from`, `date_to`) | `200`, `401`, `403` |
| `GET` | `/admin/support/tickets` | List all tickets (`status`, `priority`, `category`, `assigned_agent_id`, `search`, `limit`, `offset`) | `200`, `401`, `403` |
| `GET` | `/admin/support/tickets/{ticket_ref}` | Full ticket details including internal notes and audit logs | `200`, `401`, `403`, `404` |
| `PATCH` | `/admin/support/tickets/{ticket_ref}` | Update `status`, `priority`, or `assigned_agent_id` | `200`, `401`, `403`, `404` |
| `POST` | `/admin/support/tickets/{ticket_ref}/replies` | Legacy staff public reply endpoint (preserved for compatibility) | `200`, `400`, `401`, `403`, `404`, `409` |
| `POST` | `/admin/support/tickets/{ticket_ref}/messages` | Post customer-visible reply (`is_internal=false`) or internal staff note (`is_internal=true`) | `200`, `400`, `401`, `403`, `404`, `409` |
| `GET` | `/admin/support/tickets/{ticket_ref}/messages` | List ordered message history including internal notes | `200`, `401`, `403`, `404` |
| `POST` | `/admin/support/tickets/{ticket_ref}/escalate` | Escalate ticket, persist `SupportEscalation` and audit log, prevent duplicates | `200`, `400`, `401`, `403`, `404`, `409` |
