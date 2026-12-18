# Shipping & Delivery API Reference

Base prefix: `/api/v1`

## Customer Endpoints (`/api/v1/shipments`)

| Method | Path | Auth | Description | Status Codes |
|---|---|---|---|---|
| `GET` | `/shipments/order/{order_id}` | Customer JWT | List shipments for customer's order (customer-safe view) | `200`, `401`, `404` |
| `GET` | `/shipments/{shipment_id}` | Customer JWT | Get customer-safe shipment details | `200`, `401`, `404` |
| `GET` | `/shipments/{shipment_id}/tracking` | Customer JWT | Get customer-safe tracking timeline | `200`, `401`, `404` |

## Carrier Webhook Endpoint

| Method | Path | Auth | Description | Status Codes |
|---|---|---|---|---|
| `POST` | `/shipping/webhooks/{provider}` | `X-Shipping-Signature` | Verify & process carrier tracking webhook idempotently | `200`, `400`, `401` |

## Admin & Support Endpoints (`/api/v1/admin/shipments`)

| Method | Path | Permission | Description | Status Codes |
|---|---|---|---|---|
| `POST` | `/admin/shipments` | `shipping:manage` | Create full or partial shipment | `201`, `400`, `401`, `403`, `404`, `409` |
| `GET` | `/admin/shipments` | `shipping:read` | List shipments with filters | `200`, `401`, `403` |
| `GET` | `/admin/shipments/summary` | `shipping:read` | Shipment counts grouped by status | `200`, `401`, `403` |
| `GET` | `/admin/shipments/{shipment_id}` | `shipping:read` | Get full shipment details | `200`, `401`, `403`, `404` |
| `GET` | `/admin/shipments/{shipment_id}/tracking` | `shipping:read` | Get full tracking timeline (with actor & provider IDs) | `200`, `401`, `403`, `404` |
| `POST` | `/admin/shipments/{shipment_id}/pack` | `shipping:manage` | Mark shipment as packed | `200`, `401`, `403`, `404`, `409` |
| `POST` | `/admin/shipments/{shipment_id}/dispatch` | `shipping:manage` | Dispatch shipment via carrier & sync order fulfillment | `200`, `400`, `401`, `403`, `404`, `409`, `503` |
| `POST` | `/admin/shipments/{shipment_id}/cancel` | `shipping:manage` | Cancel pre-dispatch shipment | `200`, `401`, `403`, `404`, `409` |
| `POST` | `/admin/shipments/{shipment_id}/events` | `shipping:manage` | Record authorized internal tracking event | `200`, `401`, `403`, `404`, `409` |
