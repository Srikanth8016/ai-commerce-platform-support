# Payment Management API Reference

Base prefix: `/api/v1`

## Customer & Webhook Endpoints (`/api/v1/payments`)

| Method | Path | Auth | Description | Status Codes |
|---|---|---|---|---|
| `POST` | `/payments/intent` | Customer JWT | Create payment intent from persisted order total | `201` (new), `200` (replay), `400`, `401`, `404`, `409`, `503` |
| `GET` | `/payments/order/{order_id}` | Customer JWT | List payment attempts for customer's order | `200`, `401`, `404` |
| `GET` | `/payments/{payment_id}` | Customer JWT | Get payment details (owner only) | `200`, `401`, `404` |
| `POST` | `/payments/{payment_id}/authorize` | Customer JWT | Authorize pending payment intent | `200`, `400`, `401`, `404`, `409`, `503` |
| `POST` | `/payments/{payment_id}/capture` | Customer JWT | Capture authorized payment & mark order `paid` | `200`, `400`, `401`, `404`, `409`, `503` |
| `POST` | `/payments/{payment_id}/cancel` | Customer JWT | Cancel pending/authorized payment | `200`, `400`, `401`, `404`, `409`, `503` |
| `POST` | `/payments/webhooks/{provider}` | HMAC Signature | Receive & idempotently process provider webhook | `200`, `400`, `401`, `409`, `503` |

## Admin & Support Endpoints (`/api/v1/admin/payments`)

| Method | Path | Permission | Description | Status Codes |
|---|---|---|---|---|
| `GET` | `/admin/payments` | `payments:read` | List payments with filters (`order_id`, `user_id`, `status`, `provider`) | `200`, `401`, `403` |
| `GET` | `/admin/payments/{payment_id}` | `payments:read` | Get payment details | `200`, `401`, `403`, `404` |
| `GET` | `/admin/payments/{payment_id}/transactions` | `payments:read` | Get immutable transaction history | `200`, `401`, `403`, `404` |
| `GET` | `/admin/payments/reconciliation` | `payments:reconcile` | Generate non-destructive reconciliation report | `200`, `401`, `403` |
