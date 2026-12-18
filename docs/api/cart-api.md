# Shopping Cart API Reference (`/api/v1/cart`)

Supports authenticated customers (`Authorization: Bearer <token>`) and guests (`HttpOnly` cookie `ai_commerce_guest_cart` or `X-Guest-Cart-Token` header).

---

## Endpoints

| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/cart` | Optional (Customer or Guest) | Retrieve active cart (issues guest token/cookie if new) |
| `POST` | `/api/v1/cart/items` | Optional (Customer or Guest) | Add/increment item (`200 OK`, no stock reservation) |
| `PATCH` | `/api/v1/cart/items/{item_id}` | Owning Customer or Guest | Update item quantity (`200 OK`) |
| `DELETE` | `/api/v1/cart/items/{item_id}` | Owning Customer or Guest | Remove item (`200 OK`) |
| `DELETE` | `/api/v1/cart` | Owning Customer or Guest | Clear all items (`200 OK`) |
| `GET` | `/api/v1/cart/summary` | Optional (Customer or Guest) | Subtotal, item count, and availability summary |
| `POST` | `/api/v1/cart/merge` | Customer (`Bearer` + Guest Token) | Idempotently merge guest cart into customer cart |

---

## Example: Add Item (`POST /api/v1/cart/items`)

**Request:**
```json
{
  "product_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "variant_id": null,
  "quantity": 2
}
```

**Response (`200 OK`):**
```json
{
  "id": "c7a1b2c3-4d5e-6f70-8192-a1b2c3d4e5f6",
  "status": "active",
  "currency": "USD",
  "item_count": 1,
  "total_quantity": 2,
  "subtotal": "160.00",
  "has_unavailable_items": false,
  "items": [
    {
      "product_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
      "quantity": 2,
      "unit_price_snapshot": "80.00",
      "current_unit_price": "80.00",
      "price_changed": false,
      "line_subtotal": "160.00",
      "available_quantity": 5,
      "is_available": true
    }
  ]
}
```
