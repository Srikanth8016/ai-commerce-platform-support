# Returns Management API Reference

Base prefix: `/api/v1`

## Customer Endpoints (`/api/v1/returns`)

| Method | Path | Auth | Description | Status Codes |
|---|---|---|---|---|
| `POST` | `/returns` | Customer JWT | Create return request for delivered order | `201`, `400`, `401`, `404`, `409` |
| `GET` | `/returns` | Customer JWT | List customer's return requests | `200`, `401` |
| `GET` | `/returns/{return_id}` | Customer JWT | Get own return request details | `200`, `401`, `404` |
| `GET` | `/returns/{return_id}/history` | Customer JWT | Get append-only return status history | `200`, `401`, `404` |
| `POST` | `/returns/{return_id}/cancel` | Customer JWT | Cancel return in `requested` or `approved` status | `200`, `401`, `404`, `409` |

## Admin & Support Endpoints (`/api/v1/admin/returns`)

| Method | Path | Permission | Description | Status Codes |
|---|---|---|---|---|
| `GET` | `/admin/returns` | `returns:read` | List return requests with filters | `200`, `401`, `403` |
| `GET` | `/admin/returns/{return_id}` | `returns:read` | Get full return details | `200`, `401`, `403`, `404` |
| `POST` | `/admin/returns/{return_id}/approve` | `returns:manage` | Approve return & attach return tracking | `200`, `400`, `401`, `403`, `404`, `409` |
| `POST` | `/admin/returns/{return_id}/reject` | `returns:manage` | Reject return with mandatory reason | `200`, `400`, `401`, `403`, `404`, `409` |
| `POST` | `/admin/returns/{return_id}/receive` | `returns:manage` | Mark returned items as physically received | `200`, `400`, `401`, `403`, `404`, `409` |
| `POST` | `/admin/returns/{return_id}/inspect` | `returns:manage` | Record inspection & restock sellable items | `200`, `400`, `401`, `403`, `404`, `409` |
| `POST` | `/admin/returns/{return_id}/complete` | `returns:manage` | Complete return processing | `200`, `401`, `403`, `404`, `409` |
| `POST` | `/admin/returns/{return_id}/refund` | `refunds:issue` | Issue backend-calculated refund for return | `201`, `200`, `400`, `401`, `403`, `404`, `409`, `503` |
