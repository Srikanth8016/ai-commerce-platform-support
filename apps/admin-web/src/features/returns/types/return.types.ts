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

export type ReturnItemCondition =
  | "unopened"
  | "sellable"
  | "opened"
  | "damaged"
  | "defective"
  | "missing_parts"
  | "unsellable";

export interface ReturnItemResponse {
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

export interface ReturnStatusHistoryResponse {
  id: string;
  return_request_id: string;
  previous_status: string | null;
  new_status: string;
  reason: string | null;
  notes: string | null;
  changed_by: string | null;
  created_at: string;
}

export interface ReturnRequestResponse {
  id: string;
  return_number: string;
  order_id: string;
  user_id: string;
  status: ReturnStatus;
  return_reason: string;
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
  items: ReturnItemResponse[];
  status_history: ReturnStatusHistoryResponse[];
}

export interface ReturnListParams {
  order_id?: string;
  user_id?: string;
  status?: ReturnStatus;
  limit?: number;
  offset?: number;
}

export interface ReturnListResponse {
  items: ReturnRequestResponse[];
  total: number;
  limit: number;
  offset: number;
}

export interface ReturnApprovePayload {
  return_carrier_code?: string | null;
  return_tracking_number?: string | null;
  notes?: string | null;
}

export interface ReturnRejectPayload {
  rejection_reason: string;
  notes?: string | null;
}

export interface ReturnReceivePayload {
  notes?: string | null;
}

export interface ReturnInspectItemInput {
  order_item_id: string;
  quantity_accepted: number;
  quantity_rejected: number;
  condition: ReturnItemCondition;
  inspection_notes?: string | null;
}

export interface ReturnInspectPayload {
  items: ReturnInspectItemInput[];
  notes?: string | null;
}

export interface ReturnCompletePayload {
  notes?: string | null;
}

export interface ReturnIssueRefundPayload {
  idempotency_key: string;
  reason?: string | null;
}
