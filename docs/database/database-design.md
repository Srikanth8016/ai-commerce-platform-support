# Database Design

> **Status:** Phases 1–3.8 Implemented (`0001_enable_pgvector`, `0002_auth_rbac_tables`, `0003_product_category_tables`, `0004_inventory_tables`, `0005_cart_wishlist_tables`, `0006_order_tables`, `0007_payment_tables`, `0008_shipping_tables`, `0009_returns_refunds_tables`, `0010_reviews_tables`). Support tickets and vector embedding tables are planned for subsequent phases.

---

## 1. Database Engine & Extensions

- **Primary RDBMS:** PostgreSQL 16 (`pgvector/pgvector:pg16`)
- **Required Extensions:**
  - `pgcrypto` (UUID primary keys; `gen_random_uuid()`)
  - `vector` (`pgvector`) for dense semantic embeddings and similarity search
  - `pg_trgm` (planned for hybrid keyword/fuzzy product search)
- **ORM & Migrations:** SQLAlchemy 2.x Async (`asyncpg`) + Alembic (`backend/alembic/`)

---

## 2. Entity-Relationship Overview

```mermaid
erDiagram
    USERS ||--o| CUSTOMERS : has
    CUSTOMERS ||--o{ ADDRESSES : owns
    CATEGORIES ||--o{ CATEGORIES : parent
    CATEGORIES ||--o{ PRODUCTS : contains
    PRODUCTS ||--o{ PRODUCT_VARIANTS : has
    PRODUCT_VARIANTS ||--|| INVENTORY_ITEMS : tracked_by
    PRODUCTS ||--o{ PRODUCT_EMBEDDINGS : indexed_in
    CUSTOMERS ||--o| CARTS : owns
    CARTS ||--o{ CART_ITEMS : contains
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--o{ ORDER_ITEMS : contains
    ORDERS ||--o{ PAYMENTS : paid_via
    ORDERS ||--o{ SHIPMENTS : fulfilled_via
    ORDERS ||--o{ RETURNS : has
    RETURNS ||--o{ REFUNDS : triggers
    PRODUCTS ||--o{ REVIEWS : receives
    CUSTOMERS ||--o{ SUPPORT_TICKETS : opens
    SUPPORT_TICKETS ||--o{ SUPPORT_MESSAGES : contains
    KNOWLEDGE_DOCUMENTS ||--o{ KNOWLEDGE_CHUNKS : chunked_into
```

---

## 3. Core Commerce Schema (Planned Phases 1–2)

### 3.1 Identity & Customer Domain (`users`, `auth`, `customers`)
- **`users`**: `id (UUID PK)`, `email (UNIQUE)`, `password_hash`, `first_name`, `last_name`, `phone_number`, `is_active`, `is_verified`, `account_status (active | suspended | deactivated)`, `status_reason`, `status_changed_at`, `status_changed_by`, `created_at`, `updated_at`.
- **`user_account_status_history`**: `id (UUID PK)`, `user_id (FK -> users ON DELETE CASCADE)`, `previous_status`, `new_status`, `reason`, `changed_by (FK -> users ON DELETE SET NULL)`, `created_at`.
- **`refresh_tokens`**: `id (UUID PK)`, `user_id (FK -> users)`, `token_hash`, `expires_at`, `revoked_at`, `created_at`.
- **`customers`**: `id (UUID PK)`, `user_id (UUID UNIQUE FK -> users)`, `full_name`, `phone`, `loyalty_tier`, `created_at`.
- **`addresses`**: `id (UUID PK)`, `customer_id (FK -> customers)`, `label`, `line1`, `line2`, `city`, `state`, `postal_code`, `country_code`, `is_default`.

### 3.2 Catalog & Inventory Domain (`categories`, `products`, `inventory`)
- **`categories`**: `id (UUID PK)`, `parent_id (FK -> categories, nullable)`, `name`, `slug (UNIQUE)`, `description`, `is_active`.
- **`products`**: `id (UUID PK)`, `category_id (FK -> categories)`, `name`, `slug (UNIQUE)`, `description`, `brand`, `attributes (JSONB)`, `is_active`, `created_at`, `updated_at`.
- **`product_variants`**: `id (UUID PK)`, `product_id (FK -> products)`, `sku (UNIQUE)`, `title`, `price_cents (BIGINT)`, `currency (CHAR(3))`, `variant_options (JSONB)`, `is_active`.
- **`inventory_items`**: `id (UUID PK)`, `variant_id (UUID UNIQUE FK -> product_variants)`, `available_qty (INT)`, `reserved_qty (INT)`, `reorder_threshold (INT)`, `updated_at`.
- **`inventory_reservations`**: `id (UUID PK)`, `variant_id (FK -> product_variants)`, `order_id (FK -> orders, nullable)`, `cart_id (FK -> carts, nullable)`, `quantity (INT)`, `expires_at`, `status (active | committed | released)`.

> **Monetary Precision:** All prices, subtotals, taxes, and refunds are stored as integer minor units (`*_cents`, `BIGINT`) alongside `currency` (`CHAR(3)`), never floating-point numbers.

### 3.3 Shopping & Checkout Domain (`cart`, `wishlist`, `orders`, `payments`)
- **`carts`**: `id (UUID PK)`, `customer_id (FK -> customers, nullable)`, `session_token (nullable)`, `status (active | converted | abandoned)`, `updated_at`.
- **`cart_items`**: `id (UUID PK)`, `cart_id (FK -> carts)`, `variant_id (FK -> product_variants)`, `quantity (INT)`, `unit_price_cents (BIGINT)`.
- **`wishlists`** / **`wishlist_items`**: `id`, `customer_id`, `variant_id`, `created_at`.
- **`orders`**: `id (UUID PK)`, `order_number (UNIQUE)`, `customer_id (FK -> customers)`, `status (pending | paid | packing | shipped | delivered | cancelled)`, `subtotal_cents`, `tax_cents`, `shipping_cents`, `total_cents`, `shipping_address_snapshot (JSONB)`, `created_at`, `updated_at`.
- **`order_items`**: `id (UUID PK)`, `order_id (FK -> orders)`, `variant_id (FK -> product_variants)`, `sku_snapshot`, `title_snapshot`, `quantity`, `unit_price_cents`.
- **`payments`**: `id (UUID PK)`, `order_id (FK -> orders)`, `provider`, `provider_reference`, `idempotency_key (UNIQUE)`, `amount_cents`, `status (pending | authorized | captured | failed | refunded)`, `created_at`.

### 3.4 Fulfillment, Post-Purchase & Engagement (`shipments`, `returns`, `refunds`, `reviews`, `support`)
- **`shipments`**: `id (UUID PK)`, `order_id (FK -> orders)`, `carrier`, `tracking_number`, `status (label_created | in_transit | out_for_delivery | delivered | exception)`, `shipped_at`, `delivered_at`.
- **`returns`**: `id (UUID PK)`, `order_id (FK -> orders)`, `customer_id (FK -> customers)`, `rma_number (UNIQUE)`, `reason_code`, `reason_text`, `status (requested | approved | rejected | received | completed)`, `created_at`.
- **`return_items`**: `id (UUID PK)`, `return_id (FK -> returns)`, `order_item_id (FK -> order_items)`, `quantity`, `condition_note`.
- **`refunds`**: `id (UUID PK)`, `return_id (FK -> returns, nullable)`, `payment_id (FK -> payments)`, `amount_cents`, `status (pending | processed | failed)`, `processed_at`.
- **`reviews`**: `id (UUID PK)`, `product_id (FK -> products)`, `customer_id (FK -> customers)`, `order_id (FK -> orders, nullable)`, `rating (SMALLINT 1..5)`, `title`, `body`, `is_verified_purchase`, `created_at`.
- **`support_tickets`**: `id (UUID PK)`, `ticket_number (UNIQUE)`, `user_id (FK -> users)`, `assigned_agent_id (FK -> users, nullable)`, `order_reference`, `category`, `subject`, `description`, `status (open | in_progress | waiting_customer | escalated | resolved | closed)`, `priority (low | normal | high | urgent)`, `idempotency_key (UNIQUE, nullable)`, `resolved_at`, `escalated_at`, `closed_at`, `created_at`, `updated_at`.
- **`support_ticket_messages`**: `id (UUID PK)`, `ticket_id (FK -> support_tickets ON DELETE CASCADE)`, `sender_id (FK -> users, nullable)`, `sender_role`, `body`, `is_internal (BOOLEAN DEFAULT false)`, `created_at`, `updated_at`.
- **`support_escalations`**: `id (UUID PK)`, `escalation_number (UNIQUE)`, `conversation_id`, `user_id (FK -> users)`, `ticket_id (FK -> support_tickets, partial unique open index)`, `escalated_by (FK -> users, nullable)`, `order_reference`, `issue_category`, `reason`, `status`, `created_at`, `updated_at`.
- **`support_ticket_audit_logs`**: `id (UUID PK)`, `ticket_id (FK -> support_tickets ON DELETE CASCADE)`, `action`, `previous_status`, `new_status`, `actor_id (FK -> users, nullable)`, `reason`, `created_at`.

---

## 4. Vector & AI Persistence Schema (`pgvector`, Planned Phase 3)

Embeddings use `sentence-transformers/all-MiniLM-L6-v2` (`vector(384)` by default, configurable via `EMBEDDING_DIMENSION`).

- **`product_embeddings`**:
  - `id (UUID PK)`
  - `product_id (UUID UNIQUE FK -> products ON DELETE CASCADE)`
  - `content_hash (TEXT)` — avoids recomputing embeddings when product text has not changed
  - `embedded_text (TEXT)` — canonical concatenated title, brand, category, description, attributes
  - `embedding (vector(384))`
  - `updated_at (TIMESTAMPTZ)`
- **`knowledge_documents`**:
  - `id (UUID PK)`, `source_type (policy | faq | shipping_guide | return_policy | troubleshooting)`, `title`, `version`, `is_active`, `created_at`.
- **`knowledge_chunks`**:
  - `id (UUID PK)`, `document_id (FK -> knowledge_documents ON DELETE CASCADE)`, `chunk_index (INT)`, `chunk_text (TEXT)`, `metadata (JSONB)`, `embedding (vector(384))`.
- **`ai_conversations` & `ai_tool_executions`**:
  - Tracks LangGraph thread IDs, linked `customer_id`/`ticket_id`, Groq model used, token usage, latency, tool invocations, and escalation/approval reasons for `agent-console` auditing.

---

## 5. Indexing & Migration Standards

1. **Vector Indexes:** Create `HNSW` indexes (`vector_cosine_ops`) on `product_embeddings.embedding` and `knowledge_chunks.embedding` for low-latency cosine similarity search.
2. **Relational & JSONB Indexes:**
   - Foreign keys indexed explicitly.
   - Composite indexes on hot query paths: `(customer_id, created_at DESC)` on `orders`, `(status, updated_at)` on `support_tickets`.
   - `GIN` index on `products.attributes` and `pg_trgm` index on `products.name` for hybrid lexical + semantic search.
3. **Alembic Discipline:**
   - All schema changes happen exclusively via versioned Alembic migrations in `backend/alembic/versions/`.
   - Never modify applied migrations after merge; always add a forward migration with a working `downgrade()` where safe.
