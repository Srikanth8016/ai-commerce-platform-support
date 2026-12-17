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

export interface ShipmentItemResponse {
  id: string;
  order_item_id: string;
  quantity: number;
  created_at: string;
}

export interface AdminTrackingEventResponse {
  id: string;
  event_code: string;
  status: ShipmentStatus;
  description: string;
  location: string | null;
  event_timestamp: string;
  source: "carrier" | "internal";
  provider_event_id: string | null;
  actor_id: string | null;
  created_at: string;
}

export interface AdminShipmentResponse {
  id: string;
  shipment_number: string;
  order_id: string;
  carrier_code: string;
  carrier_shipment_id: string | null;
  tracking_number: string | null;
  tracking_url: string | null;
  shipping_method: string;
  status: ShipmentStatus;
  shipping_address_snapshot: Record<string, unknown>;
  shipped_at: string | null;
  estimated_delivery_at: string | null;
  delivered_at: string | null;
  cancelled_at: string | null;
  created_at: string;
  updated_at: string;
  items: ShipmentItemResponse[];
  tracking_events: AdminTrackingEventResponse[];
}

export interface AdminShipmentListResponse {
  items: AdminShipmentResponse[];
  total: number;
  limit: number;
  offset: number;
}

export interface ShipmentCreatePayload {
  order_id: string;
  carrier_code: string;
  shipping_method?: string | null;
  items: Array<{ order_item_id: string; quantity: number }>;
}

export interface InternalTrackingEventPayload {
  status: ShipmentStatus;
  event_code: string;
  description: string;
  location?: string | null;
}
