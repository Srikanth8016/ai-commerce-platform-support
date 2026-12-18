# Shopping Cart & Wishlist Architecture

> **Status:** Phase 3.3 — Implemented in `backend/app/modules/cart/`, `backend/app/modules/wishlist/`, and `backend/app/workers/cart_tasks.py` (pending manual migration & test verification).

---

## 1. Cart Lifecycle

```mermaid
stateDiagram-v2
    [*] --> active : Created for customer or guest
    active --> converted : Merged after login (or checkout conversion)
    active --> expired : expires_at elapsed (Celery batch or request check)
    active --> abandoned : Marked abandoned
```

- Authenticated customers have at most **one** `active` cart (`uq_carts_one_active_per_user`).
- Guest carts are bound to a cryptographically random token (`secrets.token_urlsafe(32)`), stored **only** as a SHA-256 hash (`guest_token_hash`).

---

## 2. Guest Cart Security & Cookie Settings

- Raw guest tokens are returned **only** on initial guest cart creation (`issued_guest_token` + `Set-Cookie`), never logged, and never echoed on subsequent reads.
- Hash comparison uses `hmac.compare_digest` (`cart/security.py`).
- **Recommended Cookie Configuration (implemented in `cart/router.py`):**
  - `HttpOnly=True` (prevents XSS token theft; do not use `localStorage`)
  - `Secure=True` in production (`settings.APP_ENV == "production"`)
  - `SameSite="lax"`
  - `Max-Age=14 days` (`GUEST_CART_TTL_DAYS * 86400`)

---

## 3. Why Adding to Cart Does Not Reserve Stock

- Adding or updating cart items **reads** `available_quantity` from `inventory` (`SUM(on_hand_quantity - reserved_quantity)`) and **never** increments `reserved_quantity` or creates `inventory_reservations`.
- Keeping stock unreserved during browsing prevents abandoned carts from locking warehouse inventory. Stock reservation happens atomically during checkout (Phase 3.4+).
- Availability and prices are **revalidated** every time the cart is retrieved, updated, or merged.

---

## 4. Pricing Calculation (`cart/pricing.py`)

- All monetary math uses Python `Decimal` quantized to `0.01` (`Numeric(12, 2)` in PostgreSQL).
- Authoritative unit price precedence: `variant.price_override` -> `product.sale_price` (when valid `0 <= sale_price <= base_price`) -> `product.base_price`.
- `line_subtotal = current_unit_price * quantity`; `subtotal = sum(line_subtotals)`.
- Currency consistency is enforced across all items in a cart.

---

## 5. Guest-to-Customer Cart Merging (`POST /api/v1/cart/merge`)

1. Locks the guest cart (`FOR UPDATE`) and customer's active cart (`FOR UPDATE`) in one transaction.
2. If the guest cart is already `converted`, returns immediately with `already_merged=true` (idempotent).
3. Combines matching `(product_id, variant_id)` quantities and adds unmatched items after revalidating product/variant active status, currency, and `available_quantity`.
4. Caps merged quantities at `available_quantity` and reports any skipped/partial items in `skipped_items`.
5. Marks the guest cart `converted` and clears the guest cookie.

---

## 6. Wishlist Behavior (`wishlist/`)

- Customer-authenticated only (`401` for guests); strictly scoped to `current_user.id`.
- Automatically provisions a default `"Saved Items"` wishlist (`is_default=true`) and supports additional named lists (`POST /api/v1/wishlist/lists`).
- Out-of-stock or inactive products remain saved in the wishlist with informational `is_in_stock` / `is_product_active` flags.

---

## 7. Cart Expiration Celery Task

- **Task:** `app.workers.cart_tasks.expire_stale_carts`
- Marks expired `active` carts as `expired` in bounded batches (`FOR UPDATE SKIP LOCKED`), never touching `converted` carts.
- Schedule via Celery Beat in production (e.g., hourly or daily `crontab`).
