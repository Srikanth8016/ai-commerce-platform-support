export interface OrderStatusCount {
  status: string;
  count: number;
  total_amount: string | number;
}

export interface OrderSummaryResponse {
  total_orders: number;
  total_revenue: string | number;
  pending_orders: number;
  cancelled_orders: number;
  refund_required_orders: number;
  by_status: OrderStatusCount[];
}

export interface OrderAddressSnapshot {
  full_name?: string;
  city?: string;
  state?: string;
  country?: string;
}

export interface AdminOrderItem {
  id: string;
  order_number: string;
  user_id: string;
  status: string;
  payment_status: string;
  fulfillment_status: string;
  currency: string;
  subtotal: string | number;
  discount_amount: string | number;
  tax_amount: string | number;
  shipping_amount: string | number;
  total_amount: string | number;
  shipping_address_snapshot: OrderAddressSnapshot;
  created_at: string;
  updated_at: string;
  items: Array<{
    id: string;
    product_name_snapshot: string;
    quantity: number;
    line_subtotal: string | number;
  }>;
}

export interface AdminOrderListResponse {
  items: AdminOrderItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface InventoryRecord {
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

export interface LowStockResponse {
  items: InventoryRecord[];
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

export interface RefundSummaryResponse {
  items: Array<{
    id: string;
    order_id: string;
    amount: string | number;
    currency: string;
    status: string;
    created_at: string;
  }>;
  total: number;
  limit: number;
  offset: number;
}

export interface ReconciliationReportResponse {
  generated_at: string;
  unprocessed_webhook_events: number;
  stale_pending_payments: number;
  total_discrepancies: number;
}
