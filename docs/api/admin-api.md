# Admin Customers & Users API Reference

Base prefix: `/api/v1`

All endpoints in this reference require `admin:users:manage` permission (`RoleName.ADMIN`).

---

## Endpoints

| Method | Path | Description | Status Codes |
| :--- | :--- | :--- | :--- |
| `GET` | `/admin/customers` | Paginated customer/user directory with search, role, status, date filters, and sorting | `200`, `401`, `403`, `422` |
| `GET` | `/admin/users` | Admin Console compatibility alias reusing `CustomerDirectoryService` | `200`, `401`, `403`, `422` |
| `GET` | `/admin/customers/{customer_id}` | Customer profile, roles, order summary, support summary, and status history | `200`, `401`, `403`, `404`, `422` |
| `POST` | `/admin/customers/{customer_id}/suspend` | Suspend active account, revoke refresh tokens, record audit history | `200`, `401`, `403`, `404`, `409` |
| `POST` | `/admin/customers/{customer_id}/reactivate` | Reactivate suspended account and record audit history | `200`, `401`, `403`, `404`, `409` |
| `POST` | `/admin/customers/{customer_id}/deactivate` | Deactivate and anonymize account, revoke refresh tokens, record audit history | `200`, `401`, `403`, `404`, `409` |

---

## Query Parameters (`GET /admin/customers` & `GET /admin/users`)

- `search` (`string`, max 200): Case-insensitive match on email, first name, last name, full name, or phone number.
- `role` (`string`, max 64): Filter by RBAC role name (e.g. `customer`, `support_agent`, `admin`).
- `status` (`active | suspended | deactivated`): Filter by account lifecycle status.
- `is_active` (`boolean`): Optional boolean active filter.
- `registered_from` / `registered_to` (`ISO-8601 datetime`): Filter by `created_at` range.
- `sort_by` (`created_at | name | email`, default `created_at`) & `sort_order` (`asc | desc`, default `desc`).
- `limit` (`1..100`, default `20`) & `offset` (`>= 0`, default `0`).
