# Returns & Refund Management Architecture (Phase 3.7)

> **Status:** Phase 3.7 Implemented (`return_policies`, `return_requests`, `return_items`, `return_status_history`, `refunds`, `refund_transactions`, `SandboxPaymentProvider` refunds, inventory restocking, Celery tasks).

## 1. Return Policy & Eligibility

- **`ReturnPolicy` (`return_policies` table):** Seeded with `code='default'` (`return_window_days=30`, `eligible_order_statuses=['delivered']`, `allow_partial_returns=True`, `refund_shipping_on_defective=True`, `non_returnable_product_metadata_keys=['non_returnable']`). Administrators manage policies via DB configuration without hardcoding rules in services.
- **Eligibility Checks (`app/modules/returns/policy.py`):** Locks parent `Order` (`SELECT ... FOR UPDATE`), verifies customer ownership, order status, return window relative to latest shipment `delivered_at` (or order timestamp), category/metadata non-returnable flags, and remaining returnable quantities (`order_item.quantity - sum(non-rejected/non-cancelled returns)`).

## 2. Return Lifecycle & Inspection

```text
requested -> approved | rejected | cancelled
approved -> in_transit | received | cancelled
in_transit -> received | cancelled
received -> inspecting
inspecting -> approved_for_refund | partially_completed | completed | rejected
approved_for_refund -> partially_completed | completed
partially_completed -> completed
```

- **Inventory Restocking:** During `inspect_return`, only accepted quantities with `condition IN ('unopened', 'sellable')` are restocked via `InventoryService.receive_stock(...)` using idempotency key `return:{return_id}:item:{item_id}:restock`. Damaged/defective/unsellable items are never restocked, and `quantity_restocked` prevents duplicate restocking.
- **Return Shipment Tracking:** `ReturnRequest` records `return_carrier_code`, `return_tracking_number`, and `return_shipment_reference` (simulated in sandbox; real carrier return-label generation requires a live carrier adapter).

## 3. Refund Calculation & Payment Provider Integration

- **Calculation (`app/modules/refunds/calculator.py`):** Uses `Decimal` (`ROUND_HALF_UP`). Sums `order_item.unit_price * quantity_accepted`, allocates proportional `order.discount_amount` and `order.tax_amount` (`items_subtotal / order.subtotal`, since `Order` stores order-level tax/discount), adds `order.shipping_amount` when defective full return policy applies, and caps at `payment.amount - prior_refunded_amount`.
- **Provider & Webhooks:** Extends `PaymentProvider` with `create_refund` and `retrieve_refund`, implemented deterministically in `SandboxPaymentProvider` (no real refund is issued). Reuses `/api/v1/payments/webhooks/{provider}` HMAC-SHA256 verification and `webhook_events` deduplication for `refund.succeeded` / `refund.failed` / `refund.processing` events.
- **Celery Tasks (`app/workers/returns_refunds_tasks.py`):** `reconcile_stuck_refunds`, `expire_stale_returns`, `notify_pending_return_processing` (designed for periodic Celery Beat scheduling).
