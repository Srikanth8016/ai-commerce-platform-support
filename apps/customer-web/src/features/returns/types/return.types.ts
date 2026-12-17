export type ReturnStatus =
  | "requested"
  | "approved"
  | "rejected"
  | "in_transit"
  | "received"
  | "inspecting"
  | "approved_for_refund"
  | "partially_completed"
  | "completed"
  | "cancelled";

export type ReturnReason =
  | "defective"
  | "damaged"
  | "wrong_item"
  | "missing_item"
  | "size_or_fit"
  | "not_as_described"
  | "changed_mind"
  | "other";

export interface ReturnItem {
  id: string;
  order_item_id: string;
  quantity_requested: number;
  quantity_approved: number;
  quantity_received: number;
  quantity_accepted: number;
  quantity_rejected: number;
  quantity_restocked: number;
  condition: string | null;
  inspection_notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface ReturnStatusHistory {
  id: string;
  return_request_id: string;
  previous_status: string | null;
  new_status: string;
  reason: string | null;
  notes: string | null;
  changed_by: string | null;
  created_at: string;
}

export interface ReturnRequest {
  id: string;
  return_number: string;
  order_id: string;
  user_id: string;
  status: ReturnStatus;
  return_reason: ReturnReason;
  customer_description: string | null;
  return_carrier_code: string | null;
  return_tracking_number: string | null;
  return_shipment_reference: string | null;
  requested_at: string;
  approved_at: string | null;
  rejected_at: string | null;
  received_at: string | null;
  inspected_at: string | null;
  completed_at: string | null;
  rejection_reason: string | null;
  created_at: string;
  updated_at: string;
  items: ReturnItem[];
  status_history: ReturnStatusHistory[];
}

export interface ReturnListResponse {
  items: ReturnRequest[];
  total: number;
  limit: number;
  offset: number;
}

export interface ReturnListParams {
  status?: ReturnStatus;
  limit?: number;
  offset?: number;
}

export interface ReturnItemCreateInput {
  order_item_id: string;
  quantity: number;
}

export interface ReturnRequestCreate {
  order_id: string;
  return_reason: ReturnReason;
  customer_description?: string | null;
  items: ReturnItemCreateInput[];
}
