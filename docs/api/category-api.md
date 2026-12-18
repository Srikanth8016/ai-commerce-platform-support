# Category API Reference (`/api/v1/categories`)

All endpoints are mounted under `/api/v1/categories` and documented in Swagger (`/api/docs`).

---

## Endpoints

| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/categories` | `admin` | Create category (`201 Created`) |
| `GET` | `/api/v1/categories` | Optional | List categories (`200 OK`) |
| `GET` | `/api/v1/categories/tree` | Optional | Hierarchical category tree (`200 OK`) |
| `GET` | `/api/v1/categories/{category_id}` | Optional | Get category details (`200 OK`) |
| `PATCH` | `/api/v1/categories/{category_id}` | `admin` | Update category & validate hierarchy (`200 OK`) |
| `DELETE` | `/api/v1/categories/{category_id}` | `admin` | Deactivate if linked to products/children, else delete (`200 OK`) |
| `GET` | `/api/v1/categories/{category_id}/products` | Optional | List paginated products in category (`200 OK`) |

---

## Example: Create Category (`POST /api/v1/categories`)

**Request:**
```json
{
  "name": "Electronics",
  "description": "Consumer electronics and audio gear",
  "display_order": 1
}
```

**Response (`201 Created`):**
```json
{
  "id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "name": "Electronics",
  "slug": "electronics",
  "description": "Consumer electronics and audio gear",
  "parent_id": null,
  "image_url": null,
  "is_active": true,
  "display_order": 1
}
```
