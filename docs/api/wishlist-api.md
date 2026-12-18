# Wishlist API Reference (`/api/v1/wishlist`)

All endpoints require authenticated customer access (`Authorization: Bearer <token>`).

---

## Endpoints

| Method | Path | Description |
| :--- | :--- | :--- |
| `GET` | `/api/v1/wishlist` | Retrieve (or auto-create) default `"Saved Items"` wishlist |
| `POST` | `/api/v1/wishlist/items` | Save product or variant to default or named wishlist |
| `DELETE` | `/api/v1/wishlist/items/{item_id}` | Remove item from owning wishlist |
| `DELETE` | `/api/v1/wishlist` | Clear default wishlist |
| `GET` | `/api/v1/wishlist/items` | List saved items in default wishlist |
| `GET` | `/api/v1/wishlist/contains/{product_id}` | Check whether product is saved in any wishlist |
| `POST` | `/api/v1/wishlist/lists` | Create a named wishlist (`201 Created`) |
| `GET` | `/api/v1/wishlist/lists` | List all wishlists owned by customer |

---

## Example: Add to Wishlist (`POST /api/v1/wishlist/items`)

**Request:**
```json
{
  "product_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "variant_id": null
}
```

**Response (`200 OK`):**
```json
{
  "id": "e1f2a3b4-5c6d-7e8f-9012-3456789abcdef0",
  "name": "Saved Items",
  "is_default": true,
  "item_count": 1,
  "items": [
    {
      "product_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
      "product_name": "Wireless Studio Headphones",
      "current_unit_price": "249.99",
      "currency": "USD",
      "is_product_active": true,
      "available_quantity": 0,
      "is_in_stock": false
    }
  ]
}
```
