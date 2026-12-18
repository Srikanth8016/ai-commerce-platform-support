# Product Reviews & Ratings API Reference

Base prefix: `/api/v1`

## Customer & Public Endpoints

| Method | Path | Auth | Description | Status Codes |
|---|---|---|---|---|
| `POST` | `/products/{product_id}/reviews` | Customer JWT | Submit review with backend verified-purchase check | `201`, `400`, `401`, `404`, `409` |
| `GET` | `/products/{product_id}/reviews` | Public | List approved, visible reviews (`page`, `page_size`, `rating`, `verified_purchase`, `sort_by`, `sort_order`) | `200` |
| `GET` | `/products/{product_id}/rating-summary` | Public | Get SQL-computed rating average & distribution | `200` |
| `GET` | `/reviews/{review_id}` | Public | Get single approved public review | `200`, `404` |
| `PATCH` | `/reviews/{review_id}` | Owner JWT | Update own review (returns to moderation queue) | `200`, `400`, `401`, `404` |
| `DELETE` | `/reviews/{review_id}` | Owner JWT | Soft-delete own review | `204`, `401`, `404` |
| `POST` | `/reviews/{review_id}/vote` | Customer JWT | Cast or change `helpful` / `unhelpful` vote | `200`, `401`, `404`, `409` |
| `DELETE` | `/reviews/{review_id}/vote` | Customer JWT | Remove own vote | `200`, `401`, `404` |
| `POST` | `/reviews/{review_id}/report` | Customer JWT | Report inappropriate review | `201`, `401`, `404`, `409` |

## Admin & Support Endpoints (`/api/v1/admin/reviews`)

| Method | Path | Permission | Description | Status Codes |
|---|---|---|---|---|
| `GET` | `/admin/reviews` | `reviews:read` | List reviews with moderation filters | `200`, `401`, `403` |
| `GET` | `/admin/reviews/{review_id}` | `reviews:read` | Get full review & moderation history | `200`, `401`, `403`, `404` |
| `POST` | `/admin/reviews/{review_id}/approve` | `reviews:moderate` | Approve review for public display | `200`, `401`, `403`, `404`, `409` |
| `POST` | `/admin/reviews/{review_id}/reject` | `reviews:moderate` | Reject review with mandatory reason | `200`, `400`, `401`, `403`, `404`, `409` |
| `POST` | `/admin/reviews/{review_id}/hide` | `reviews:moderate` | Hide approved review with mandatory reason | `200`, `400`, `401`, `403`, `404`, `409` |
| `POST` | `/admin/reviews/{review_id}/restore` | `reviews:moderate` | Restore hidden/rejected review | `200`, `401`, `403`, `404`, `409` |
| `GET` | `/admin/reviews/reports` | `reviews:read` | List review reports | `200`, `401`, `403` |
| `POST` | `/admin/reviews/reports/{report_id}/resolve` | `reviews:moderate` | Resolve or dismiss review report | `200`, `400`, `401`, `403`, `404`, `409` |
| `GET` | `/admin/reviews/summary` | `reviews:read` | Moderation queue & rating summary | `200`, `401`, `403` |
