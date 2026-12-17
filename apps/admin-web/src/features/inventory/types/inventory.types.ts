export interface InventoryResponse {
  id: string;
  product_id: string;
  variant_id: string | null;
  warehouse_code: string;
  on_hand_quantity: number;
  reserved_quantity: number;
  available_quantity: number;
  reorder_level: number;
  created_at: string;
  updated_at: string;
}

export interface InventoryListResponse {
  items: InventoryResponse[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface InventoryListParams {
  page?: number;
  page_size?: number;
  product_id?: string;
  variant_id?: string;
  warehouse_code?: string;
}

export interface LowStockResponse {
  items: InventoryResponse[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  alert_type: "low_stock" | "out_of_stock";
}

export interface InventorySummaryResponse {
  total_records: number;
  total_on_hand: number;
  total_reserved: number;
  total_available: number;
  low_stock_count: number;
  out_of_stock_count: number;
}

export interface InventoryTransactionResponse {
  id: string;
  inventory_id: string;
  transaction_type: string;
  quantity: number;
  reference_type: string | null;
  reference_id: string | null;
  idempotency_key: string | null;
  reason: string | null;
  notes: string | null;
  performed_by: string | null;
  created_at: string;
}

export interface InventoryTransactionListResponse {
  items: InventoryTransactionResponse[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface InventoryUpdatePayload {
  reorder_level: number;
}

export interface StockAdjustmentPayload {
  adjustment: number;
  reason: string;
  notes?: string | null;
  reference_type?: string | null;
  reference_id?: string | null;
}

export interface StockReceivePayload {
  quantity: number;
  reason?: string | null;
  notes?: string | null;
  reference_type?: string | null;
  reference_id?: string | null;
}
