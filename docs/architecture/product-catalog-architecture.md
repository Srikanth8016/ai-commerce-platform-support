# Product & Category Catalog Architecture

> **Status:** Phase 3.1 — Implemented in `backend/app/modules/products/` and `backend/app/modules/categories/` (pending manual migration & test execution).

---

## 1. Domain Design

The catalog subsystem is split cleanly into two modular monolith domains:
- **`categories`**: Nested category hierarchy (`parent_id` self-referential FK), display ordering, active status, and safe delete/deactivate behavior.
- **`products`**: Product lifecycle (`draft` -> `active` -> `archived`), `Numeric(12, 2)` / `Decimal` pricing, many-to-many `product_categories`, URL-based `product_images` (enforcing at most one primary image via partial unique index), and extensible `product_variants`.

---

## 2. Key Architectural Decisions

1. **Exact Decimal Money (`Numeric(12, 2)`):** All prices (`base_price`, `sale_price`, `price_override`) use `Decimal` in Pydantic and `Numeric(12, 2)` in PostgreSQL—never floating-point types.
2. **Cycle-Free Nested Categories:** Enforced at two levels—PostgreSQL `CHECK (parent_id IS NULL OR parent_id != id)` prevents direct self-parenting, and `CategoryService._validate_parent_assignment()` walks the ancestor chain to prevent multi-hop cycles. `/api/v1/categories/tree` loads all matching categories in a single query and assembles the tree in memory (`O(n)`).
3. **Zero N+1 Product Queries:** `ProductRepository` uses `selectinload` on `images`, `variants`, and `category_links`, with SQL-level `COUNT(*)` + `OFFSET/LIMIT` pagination (`page_size` capped at 100).
4. **Media Storage Abstraction (`products/storage.py`):** `MediaStoragePort` + `ExternalURLMediaStorage` prepares for future S3-compatible object storage without storing binary image blobs in PostgreSQL.
5. **Visibility & RBAC:** Unauthenticated users and `customer` users only see `active` products and `is_active = True` categories. `admin` users manage all catalog mutations, view `draft`/`archived` products, and search by SKU (`support_agent` can also search by SKU in read mode).
