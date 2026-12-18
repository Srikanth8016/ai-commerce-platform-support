# Order Management & Checkout API Reference

Base prefix: `/api/v1`

## Customer Endpoints (`/api/v1/orders`)

All customer endpoints require an authenticated user (`Authorization: Bearer <access_token>`).

| Method | Path | Description | Status Codes |
|---|---|---|---|
| `POST` | `/orders/checkout` | Convert active cart into a pending order with atomic stock reservation | `201` (created), `200` (idempotent replay), `400`, `401`, `409` |
| `GET` | `/orders` | List authenticated customer's orders (`status`, `limit`, `offset`) | `200`, `401` |
| `GET` | `/orders/number/{order_number}` | Get customer order by human-readable `order_number` | `200`, `401`, `404` |
| `GET` | `/orders/{order_id}` | Get customer order by UUID | `200`, `401`, `404` |
| `POST` | `/orders/{order_id}/cancel` | Cancel an eligible (`pending` or `confirmed`) customer order | `200`, `401`, `404`, `409` |
| `GET` | `/orders/{order_id}/history` | Get immutable status transition history for the order | `200`, `401`, `404` |

### `POST /api/v1/orders/checkout` Request Body

```json
{
  "shipping_address": {
    "full_name": "Priya Nair",
    "phone_number": "+14155550123",
    "line1": "742 Evergreen Terrace",
    "line2": null,
    "city": "San Jose",
    "state": "CA",
    "postal_code": "95112",
    "country": "US"
  },
  "billing_address": null,
  "shipping_method": "standard",
  "customer_notes": "Leave at front desk",
  "idempotency_key": "checkout-uuid-or-client-key-001"
}
```

## Admin Endpoints (`/api/v1/admin/orders`)

Require `orders:read` for `GET` endpoints and `orders:manage` for `PATCH` endpoints.

| Method | Path | Description | Status Codes |
|---|---|---|---|
| `GET` | `/admin/orders` | List all orders with `status`, `payment_status`, `fulfillment_status`, `user_id`, `order_number` filters | `200`, `401`, `403` |
| `GET` | `/admin/orders/summary` | Aggregate order counts, gross revenue, and `refund_required` count | `200`, `401`, `403` |
| `GET` | `/admin/orders/{order_id}` | Get full order details, idempotency key, and audit history | `200`, `401`, `403`, `404` |
| `PATCH` | `/admin/orders/{order_id}/status` | Transition order lifecycle status via validated state machine | `200`, `401`, `403`, `404`, `409` |
