export type OrderStatus =
  | "pending"
  | "confirmed"
  | "processing"
  | "shipped"
  | "delivered"
  | "cancelled";

export type PaymentStatus =
  | "pending"
  | "authorized"
  | "paid"
  | "failed"
  | "refunded"
  | "partially_refunded";

export type FulfillmentStatus =
  | "unfulfilled"
  | "partially_fulfilled"
  | "fulfilled"
  | "cancelled";

export const ALLOWED_ORDER_TRANSITIONS: Record<OrderStatus, OrderStatus[]> = {
  pending: ["confirmed", "cancelled"],
  confirmed: ["processing", "cancelled"],
  processing: ["shipped", "cancelled"],
  shipped: ["delivered"],
  delivered: [],
  cancelled: [],
};

export interface OrderAddressSnapshot {
  full_name?: string;
  phone_number?: string;
  line1?: string;
  line2?: string | null;
  city?: string;
  state?: string;
  postal_code?: string;
  country?: string;
}

export interface OrderItemResponse {
  id: string;
  product_id: string | null;
  variant_id: string | null;
  product_name_snapshot: string;
  sku_snapshot: string;
  variant_name_snapshot: string | null;
  unit_price: string | number;
  quantity: number;
  line_subtotal: string | number;
  currency: string;
  product_metadata_snapshot: Record<string, unknown>;
  created_at: string;
}

export interface OrderStatusHistoryResponse {
  id: string;
  order_id: string;
  previous_status: string | null;
  new_status: string;
  reason: string | null;
  notes: string | null;
  changed_by: string | null;
  created_at: string;
}

export interface AdminOrderResponse {
  id: string;
  order_number: string;
  user_id: string;
  status: OrderStatus;
  payment_status: PaymentStatus;
  fulfillment_status: FulfillmentStatus;
  currency: string;
  subtotal: string | number;
  discount_amount: string | number;
  tax_amount: string | number;
  shipping_amount: string | number;
  total_amount: string | number;
  shipping_address_snapshot: OrderAddressSnapshot;
  billing_address_snapshot: OrderAddressSnapshot;
  shipping_method: string | null;
  customer_notes: string | null;
  refund_required: boolean;
  confirmed_at: string | null;
  cancelled_at: string | null;
  created_at: string;
  updated_at: string;
  items: OrderItemResponse[];
  idempotency_key: string;
  status_history: OrderStatusHistoryResponse[];
}

export interface AdminOrderListParams {
  status?: OrderStatus;
  payment_status?: PaymentStatus;
  fulfillment_status?: FulfillmentStatus;
  order_number?: string;
  limit?: number;
  offset?: number;
}

export interface AdminOrderListResponse {
  items: AdminOrderResponse[];
  total: number;
  limit: number;
  offset: number;
}

export interface AdminOrderStatusUpdatePayload {
  status: OrderStatus;
  reason?: string | null;
  notes?: string | null;
}
