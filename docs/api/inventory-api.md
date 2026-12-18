# Inventory API Reference (`/api/v1/inventory`)

All endpoints require authentication and explicit RBAC permissions (`inventory:read` or `inventory:manage`) and are documented in Swagger (`/api/docs`).

---

## Endpoints

| Method | Path | Permission | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/inventory` | `inventory:manage` | Create warehouse inventory record (`201 Created`) |
| `GET` | `/api/v1/inventory` | `inventory:read` | Paginated inventory list (`200 OK`) |
| `GET` | `/api/v1/inventory/low-stock` | `inventory:read` | Items with `available_quantity <= reorder_level` |
| `GET` | `/api/v1/inventory/out-of-stock` | `inventory:read` | Items with `available_quantity <= 0` |
| `GET` | `/api/v1/inventory/summary` | `inventory:read` | Aggregated stock totals and alert counts |
| `GET` | `/api/v1/inventory/reservations` | `inventory:read` | Paginated reservations list |
| `GET` | `/api/v1/inventory/product/{product_id}` | `inventory:read` | Stock records for a product |
| `GET` | `/api/v1/inventory/{inventory_id}` | `inventory:read` | Single inventory record details |
| `PATCH` | `/api/v1/inventory/{inventory_id}` | `inventory:manage` | Update `reorder_level` |
| `POST` | `/api/v1/inventory/{inventory_id}/receive` | `inventory:manage` | Receive physical stock |
| `POST` | `/api/v1/inventory/{inventory_id}/adjust` | `inventory:manage` | Adjust stock (`reason` required) |
| `POST` | `/api/v1/inventory/{inventory_id}/reserve` | `inventory:manage` | Reserve available stock (`201 Created`) |
| `POST` | `/api/v1/inventory/reservations/{reservation_id}/release` | `inventory:manage` | Release active reservation |
| `POST` | `/api/v1/inventory/reservations/{reservation_id}/confirm` | `inventory:manage` | Confirm reservation & deduct physical stock |
| `POST` | `/api/v1/inventory/{inventory_id}/return` | `inventory:manage` | Process sellable (`restock`) or damaged return |
| `GET` | `/api/v1/inventory/{inventory_id}/transactions` | `inventory:read` | Paginated immutable transaction ledger |

---

## Example: Reserve Stock (`POST /api/v1/inventory/{inventory_id}/reserve`)

**Request:**
```json
{
  "quantity": 2,
  "reservation_reference": "checkout-session-9001",
  "ttl_minutes": 15
}
```

**Response (`201 Created`):**
```json
{
  "id": "d290f1ee-6c54-4b01-90e6-d701748f0851",
  "inventory_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "order_id": null,
  "reservation_reference": "checkout-session-9001",
  "quantity": 2,
  "status": "active",
  "expires_at": "2026-12-16T10:15:00Z"
}
```
