# Shipping & Delivery Management Architecture (Phase 3.6)

> **Status:** Phase 3.6 Implemented (`shipping_carriers`, `shipments`, `shipment_items`, `shipment_tracking_events`, `shipping_webhook_events`, `SandboxShippingProvider`, HMAC-SHA256 carrier webhooks, Celery shipping tasks).

## 1. Carrier Abstraction & Sandbox Provider

- **`ShippingProvider` (`app/modules/shipping/providers/base.py`)**: Protocol defining `create_shipment`, `retrieve_shipment`, `cancel_shipment`, `verify_webhook_signature`, and `parse_webhook_event`.
- **`ShippingCarrier` table**: Stores carrier metadata (`code`, `name`, `is_active`, `supported_services`, `config_metadata`) without ever storing secrets in the database. Carrier API keys and webhook secrets live in `Settings` (`SHIPPING_API_KEY`, `SHIPPING_WEBHOOK_SECRET`).
- **`SandboxShippingProvider` (`app/modules/shipping/providers/sandbox.py`)**: Deterministic local simulator generating `SIM-TRK-...` tracking numbers and `sim_shp_...` IDs. No live carrier APIs are connected.

## 2. Partial Shipments & Item Allocation

- Creating a shipment acquires `SELECT ... FOR UPDATE` on the parent `Order`, validates `order.status != 'cancelled'`, `order.payment_status IN ('paid', 'authorized')`, and `order.shipping_address_snapshot` required fields.
- Remaining unfulfilled quantity per `order_item_id` is computed from `shipment_items` across all non-cancelled shipments for the order, preventing over-fulfillment under concurrent requests.

## 3. Shipment State Machine

```text
pending -> ready_to_ship | packed | cancelled
ready_to_ship -> packed | cancelled
packed -> dispatched | cancelled
dispatched -> in_transit | out_for_delivery | delivered | delivery_failed | returned_to_sender
in_transit -> out_for_delivery | delivered | delivery_failed | returned_to_sender
out_for_delivery -> delivered | delivery_failed | returned_to_sender
delivery_failed -> in_transit | out_for_delivery | delivered | returned_to_sender
```

Terminal states: `delivered`, `returned_to_sender`, `cancelled`. Stale carrier events cannot revert terminal shipments.

## 4. Order Fulfillment Definition

- **`unfulfilled`:** 0 units in active shipped/delivered states (`dispatched`, `in_transit`, `out_for_delivery`, `delivered`, `delivery_failed`).
- **`partially_fulfilled`:** Some, but not all, ordered units are in active shipped/delivered states.
- **`fulfilled`:** All ordered units have been dispatched or delivered.
- **`Order.status = 'delivered'`:** Set only when **all** ordered units are in `ShipmentStatus.DELIVERED`. Shipping operations never modify `Order.payment_status`.

## 5. Webhook Security & Background Tasks

- `POST /api/v1/shipping/webhooks/{provider}` verifies `X-Shipping-Signature` (`t=<ts>,v1=<hmac_sha256>`) with a 300-second replay window and deduplicates via `shipping_webhook_events` (`UNIQUE (provider, provider_event_id)`).
- Celery tasks (`app/workers/shipping_tasks.py`): `detect_stale_shipments`, `sync_shipment_tracking`, and `reconcile_shipment_statuses` (designed for periodic Celery Beat scheduling).

## 6. Known Limitations

- `SandboxShippingProvider` simulates carrier tracking locally; live carrier adapters (FedEx, UPS, Shippo, etc.) will plug into `get_shipping_provider()` in a future integration phase.
