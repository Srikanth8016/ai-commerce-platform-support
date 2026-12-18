# Order Management & Checkout Architecture (Phase 3.4)

> **Status:** Phase 3.4 Implemented (`orders`, `order_items`, `order_status_history`, Celery order tasks).

## 1. Design Goals

- **Atomic Checkout:** Converting a customer's active cart into an order, reserving stock across warehouses, and marking the cart `converted` happen inside a single PostgreSQL transaction. Any stock shortfall or validation failure rolls back the entire transaction.
- **Historical Snapshot Integrity:** `orders` stores immutable `shipping_address_snapshot` and `billing_address_snapshot` JSONB payloads, while `order_items` stores `product_name_snapshot`, `sku_snapshot`, `variant_name_snapshot`, `unit_price`, `line_subtotal`, and `product_metadata_snapshot`. Later catalog edits or deletions never alter historical orders.
- **Backend-Authoritative Decimal Pricing:** All monetary math (`subtotal`, `discount_amount`, `tax_amount`, `shipping_amount`, `total_amount`) uses `Decimal` (`Numeric(12, 2)`) with `ROUND_HALF_UP`. Frontend-submitted prices are never accepted.
- **Idempotency & Concurrency Safety:**
  - `orders` enforces `UNIQUE (user_id, idempotency_key)` and stores a SHA-256 `request_fingerprint` of the checkout payload.
  - Replaying the same key with the same payload returns `200 OK` with the existing order; reusing the key with a different payload raises `409 Conflict`.
  - Candidate `Inventory` rows are locked in ascending `Inventory.id` order (`SELECT ... FOR UPDATE`) to prevent deadlocks and overselling under concurrent checkouts.

## 2. State Machines

Order lifecycle (`OrderStatus`), payment (`PaymentStatus`), and fulfillment (`FulfillmentStatus`) states are tracked independently:

```text
pending -> confirmed | cancelled
confirmed -> processing | cancelled
processing -> shipped | cancelled
shipped -> delivered
delivered -> (terminal)
cancelled -> (terminal)
```

- **Customer Cancellation:** Permitted only in `pending` or `confirmed` status.
- **Admin Cancellation:** Permitted from `pending`, `confirmed`, or `processing`.
- **Cancellation Side Effects:** Releases all active `InventoryReservation` records linked to `order_id`, appends `stock_released` ledger entries, sets `fulfillment_status = cancelled`, and sets `refund_required = true` when `payment_status` is `paid` or `authorized` (no automatic refund execution in Phase 3.4).

## 3. Background Workers (`app/workers/order_tasks.py`)

- `expire_stale_pending_orders`: Finds `pending` orders older than the configured TTL using `FOR UPDATE SKIP LOCKED`, cancels them, and releases their inventory reservations.
- `send_order_confirmation_notification` / `send_order_status_notification`: Idempotent notification task placeholders for downstream email/push delivery.
