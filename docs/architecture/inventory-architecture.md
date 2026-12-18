# Inventory Architecture

> **Status:** Phase 3.2 — Implemented in `backend/app/modules/inventory/` and `backend/app/workers/inventory_tasks.py` (pending manual migration & test execution).

---

## 1. Quantity Model & Invariants

```text
available_quantity = on_hand_quantity - reserved_quantity
```

- **`on_hand_quantity`**: Physical stock currently in the warehouse (`>= 0`).
- **`reserved_quantity`**: Stock temporarily allocated to active pending orders/checkouts (`>= 0` and `<= on_hand_quantity`).
- **`available_quantity`**: Purchasable stock (`on_hand_quantity - reserved_quantity`).

PostgreSQL enforces these invariants via `CHECK` constraints (`on_hand_quantity >= 0`, `reserved_quantity >= 0`, `reserved_quantity <= on_hand_quantity`).

---

## 2. Reservation Lifecycle

```mermaid
stateDiagram-v2
    [*] --> active : reserve_stock (SELECT FOR UPDATE)
    active --> confirmed : confirm_reservation (deducts on_hand & reserved)
    active --> released : release_reservation (decrements reserved only)
    active --> cancelled : release_reservation(mark_cancelled=true)
    active --> expired : expire_reservations Celery batch
```

---

## 3. Stock Transaction Types (Immutable Ledger)

Every stock mutation appends a positive-quantity record to `inventory_transactions` inside the same database transaction:

- `stock_received` — Supplier/initial stock receipt (`on_hand += qty`)
- `stock_adjustment` — Authorized positive or negative correction (`reason` required; cannot go below `0` or `reserved_quantity`)
- `stock_reserved` — Checkout reservation (`reserved += qty`)
- `stock_released` — Reservation release, cancellation, or expiration (`reserved -= qty`)
- `stock_deducted` — Order confirmation (`on_hand -= qty`, `reserved -= qty`)
- `stock_returned` — Restockable customer return (`on_hand += qty`)
- `stock_damaged` — Damaged/unsellable return (`on_hand` unchanged)

---

## 4. Concurrency & Overselling Prevention

1. PostgreSQL is the **sole source of truth** for stock correctness (Redis is not relied upon for stock locking).
2. Every stock mutation acquires a row-level lock via `SELECT ... FROM inventory WHERE id = :id FOR UPDATE`.
3. Multi-row batch operations (`get_many_for_update`) lock inventory rows in ascending UUID order to prevent deadlocks.
4. `available_quantity` is recalculated **after** acquiring the lock, and partial unique indexes prevent duplicate `(product_id, variant_id, warehouse_code)` rows and duplicate active reservations.

---

## 5. Celery Reservation Expiration Workflow

- **Task:** `app.workers.inventory_tasks.expire_stale_reservations`
- **Mechanism:** Queries expired `active` reservations using `FOR UPDATE SKIP LOCKED` in bounded batches (`batch_size=100`), locks affected `inventory` rows in sorted order, decrements `reserved_quantity`, sets `status="expired"`, and appends `stock_released` transactions idempotently.
- **Production Scheduling:** Configure Celery Beat to invoke `app.workers.inventory_tasks.expire_stale_reservations` every 1–5 minutes (e.g., `crontab(minute="*/1")`).

---

## 6. Low-Stock Alerts & Production Considerations

- `available_quantity <= reorder_level` triggers `LowStockNotifierPort` (`LoggingLowStockNotifier` placeholder in Phase 3.2; ready for future email/Slack/webhook adapters).
- Retried `receive`, `adjust`, and `return` requests accept `idempotency_key` (`UNIQUE` index) to reject duplicate mutations safely.
