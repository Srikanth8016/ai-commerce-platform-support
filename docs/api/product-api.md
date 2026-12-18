# Product API Reference (`/api/v1/products`)

All endpoints are mounted under `/api/v1/products` and documented in Swagger (`/api/docs`).

---

## Endpoints

| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/products` | `admin` | Create a product (`201 Created`) |
| `GET` | `/api/v1/products` | Optional | Paginated search, filter, and sort (`200 OK`) |
| `GET` | `/api/v1/products/slug/{slug}` | Optional | Get product by unique URL slug (`200 OK`) |
| `GET` | `/api/v1/products/{product_id}` | Optional | Get product by UUID (`200 OK`) |
| `PATCH` | `/api/v1/products/{product_id}` | `admin` | Partial update (`200 OK`) |
| `DELETE` | `/api/v1/products/{product_id}` | `admin` | Soft-archive product (`status="archived"`, `is_active=false`) |
| `GET` | `/api/v1/products/{product_id}/images` | Optional | List image metadata (`200 OK`) |
| `POST` | `/api/v1/products/{product_id}/images` | `admin` | Add image metadata (`201 Created`) |
| `DELETE` | `/api/v1/products/{product_id}/images/{image_id}` | `admin` | Remove image metadata (`204 No Content`) |
| `POST` | `/api/v1/products/{product_id}/variants` | `admin` | Add a product variant (`201 Created`) |

---

## Example: Create Product (`POST /api/v1/products`)

**Request:**
```json
{
  "name": "Wireless Studio Headphones",
  "sku": "WSH-2026",
  "brand": "AudioTech",
  "base_price": "299.99",
  "sale_price": "249.99",
  "currency": "USD",
  "status": "active",
  "is_featured": true,
  "category_ids": ["3fa85f64-5717-4562-b3fc-2c963f66afa6"]
}
```

**Response (`201 Created`):**
```json
{
  "id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "name": "Wireless Studio Headphones",
  "slug": "wireless-studio-headphones",
  "sku": "WSH-2026",
  "brand": "AudioTech",
  "base_price": "299.99",
  "sale_price": "249.99",
  "currency": "USD",
  "status": "active",
  "is_featured": true,
  "is_active": true,
  "metadata": {},
  "category_ids": ["3fa85f64-5717-4562-b3fc-2c963f66afa6"],
  "images": [],
  "variants": []
}
```
