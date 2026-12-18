# Refund Management API Reference

Base prefix: `/api/v1`

## Customer Endpoints (`/api/v1/refunds`)

| Method | Path | Auth | Description | Status Codes |
|---|---|---|---|---|
| `GET` | `/refunds` | Customer JWT | List authenticated customer's refunds | `200`, `401` |
| `GET` | `/refunds/{refund_id}` | Customer JWT | Get own refund details | `200`, `401`, `404` |

## Admin & Support Endpoints (`/api/v1/admin/refunds`)

| Method | Path | Permission | Description | Status Codes |
|---|---|---|---|---|
| `GET` | `/admin/refunds` | `refunds:read` | List refunds with `order_id` and `status` filters | `200`, `401`, `403` |
| `GET` | `/admin/refunds/{refund_id}` | `refunds:read` | Get full refund details | `200`, `401`, `403`, `404` |
| `GET` | `/admin/refunds/{refund_id}/transactions` | `refunds:read` | Get append-only refund transaction history | `200`, `401`, `403`, `404` |
| `POST` | `/admin/returns/{return_id}/refund` | `refunds:issue` | Issue idempotent refund for `approved_for_refund` return | `201`, `200`, `400`, `401`, `403`, `404`, `409`, `503` |
