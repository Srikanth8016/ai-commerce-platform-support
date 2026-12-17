export type OrderStatus =
  | "pending"
  | "confirmed"
  | "processing"
  | "shipped"
  | "delivered"
  | "cancelled";

export type OrderPaymentStatus =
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

export type ShipmentStatus =
  | "pending"
  | "ready_to_ship"
  | "packed"
  | "dispatched"
  | "in_transit"
  | "out_for_delivery"
  | "delivered"
  | "delivery_failed"
  | "returned_to_sender"
  | "cancelled";

export type TrackingEventSource = "carrier" | "internal";

export type ShippingMethod = "standard" | "express" | "pickup";

export interface AddressSnapshot {
  full_name: string;
  phone_number: string;
  line1: string;
  line2?: string | null;
  city: string;
  state: string;
  postal_code: string;
  country: string;
}

export interface CheckoutRequest {
  shipping_address: AddressSnapshot;
  billing_address?: AddressSnapshot | null;
  shipping_method: ShippingMethod;
  customer_notes?: string | null;
  idempotency_key: string;
}

export interface OrderCancelRequest {
  reason?: string | null;
  notes?: string | null;
}

export interface OrderItem {
  id: string;
  product_id: string | null;
  variant_id: string | null;
  product_name_snapshot: string;
  sku_snapshot: string;
  variant_name_snapshot: string | null;
  unit_price: string;
  quantity: number;
  line_subtotal: string;
  currency: string;
  product_metadata_snapshot: Record<string, unknown>;
  created_at: string;
}

export interface Order {
  id: string;
  order_number: string;
  user_id: string;
  status: OrderStatus;
  payment_status: OrderPaymentStatus;
  fulfillment_status: FulfillmentStatus;
  currency: string;
  subtotal: string;
  discount_amount: string;
  tax_amount: string;
  shipping_amount: string;
  total_amount: string;
  shipping_address_snapshot: AddressSnapshot & Record<string, unknown>;
  billing_address_snapshot: AddressSnapshot & Record<string, unknown>;
  shipping_method: string | null;
  customer_notes: string | null;
  refund_required: boolean;
  confirmed_at: string | null;
  cancelled_at: string | null;
  created_at: string;
  updated_at: string;
  items: OrderItem[];
}

export interface OrderListResponse {
  items: Order[];
  total: number;
  limit: number;
  offset: number;
}

export interface OrderListParams {
  status?: OrderStatus;
  limit?: number;
  offset?: number;
}

export interface OrderStatusHistoryEntry {
  id: string;
  order_id: string;
  previous_status: string | null;
  new_status: string;
  reason: string | null;
  notes: string | null;
  changed_by: string | null;
  created_at: string;
}

export interface ShipmentItem {
  id: string;
  order_item_id: string;
  quantity: number;
  created_at: string;
}

export interface CustomerTrackingEvent {
  id: string;
  event_code: string;
  status: ShipmentStatus;
  description: string;
  location: string | NoneOrString;
  event_timestamp: string;
  source: TrackingEventSource;
}

type NoneOrString = string | null;

export interface CustomerShipment {
  id: string;
  shipment_number: string;
  order_id: string;
  carrier_code: string;
  tracking_number: string | null;
  tracking_url: string | null;
  shipping_method: string;
  status: ShipmentStatus;
  shipped_at: string | null;
  estimated_delivery_at: string | null;
  delivered_at: string | null;
  cancelled_at: string | null;
  created_at: string;
  items: ShipmentItem[];
  tracking_events: CustomerTrackingEvent[];
}

export interface Refund {
  id: string;
  refund_number: string;
  order_id: string;
  payment_id: string;
  return_request_id: string | null;
  user_id: string;
  provider: string;
  provider_refund_id: string | null;
  amount: string;
  currency: string;
  status: string;
  reason: string;
  failure_code: string | null;
  failure_message: string | null;
  requested_at: string;
  processed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface RefundListResponse {
  items: Refund[];
  total: number;
  limit: number;
  offset: number;
}
