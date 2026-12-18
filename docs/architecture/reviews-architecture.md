# Product Reviews & Ratings Architecture (Phase 3.8)

> **Status:** Phase 3.8 Implemented (`product_reviews`, `review_images`, `review_helpful_votes`, `review_reports`, `review_moderation_history`, SQL rating aggregation, product catalog integration).

## 1. Review Eligibility & Uniqueness Policy

- **Uniqueness Policy:** One active (non-deleted) review per `(user_id, product_id)` enforced by PostgreSQL partial unique index `uq_product_reviews_user_product_active` (`WHERE is_deleted = false`).
- **Verified Purchase Validation:** Derived exclusively on the backend (`ReviewRepository.find_verified_purchase_order_item`). A review is marked `is_verified_purchase = true` only if the customer owns a `delivered` order containing the `product_id` with `payment_status IN ('paid', 'partially_refunded')` and remaining non-returned quantity (`accepted_return_qty < ordered_qty`).
- **Configurable Policy (`ReviewPolicyConfig`):** Defaults to `default_moderation_status = pending` and `allow_unverified_reviews = true` (can be switched to `require_verified_purchase = true` without code rewrites).

## 2. Moderation Lifecycle & Future AI Hook

```text
pending -> approved | rejected | hidden
approved -> hidden | rejected
rejected -> approved | pending
hidden -> approved | rejected
```

- Only reviews with `moderation_status = 'approved'`, `is_visible = true`, and `is_deleted = false` appear publicly or contribute to rating aggregates.
- Rejection and hiding require explicit reasons recorded in append-only `review_moderation_history`.
- `AIModerationAdvisor` protocol (`app/modules/reviews/moderation.py`) prepares an advisory interface for future AI-assisted moderation while keeping final authority with human administrators.

## 3. Helpful Votes, Reports & Image Metadata

- **Votes (`review_helpful_votes`):** `UNIQUE (review_id, user_id)` prevents duplicate votes; self-voting is blocked; users may switch between `helpful` and `unhelpful` or delete their vote.
- **Reports (`review_reports`):** Partial unique index on `(review_id, reported_by)` where `status = 'pending'` prevents duplicate active reports. Reporting increments `reported_count` without auto-hiding the review.
- **Images (`review_images`):** Stores validated HTTP/HTTPS URLs, optional `storage_key` for future S3-compatible object storage, `alt_text`, and `file_size_bytes <= 5MB`. No binary images are stored in PostgreSQL.

## 4. SQL Rating Aggregation & Product Integration

- `RatingAggregationService` (`app/modules/reviews/aggregation.py`) computes weighted `average_rating`, `total_reviews`, `verified_purchase_count`, and 1–5 star counts/percentages directly in PostgreSQL without loading reviews into memory.
- `ProductService` batch-loads `average_rating` and `review_count` via `get_bulk_product_briefs(product_ids)` to avoid N+1 queries.
