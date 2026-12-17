export type RefundStatus =
  | "pending"
  | "processing"
  | "succeeded"
  | "failed"
  | "cancelled";

export interface RefundTransactionResponse {
  id: string;
  refund_id: string;
  provider_transaction_id: string | null;
  transaction_type: string;
  amount: string | number;
  currency: string;
  status: string;
  provider_reference: string | null;
  created_at: string;
}

export interface RefundResponse {
  id: string;
  refund_number: string;
  order_id: string;
  payment_id: string;
  return_request_id: string | null;
  user_id: string;
  provider: string;
  provider_refund_id: string | null;
  amount: string | number;
  currency: string;
  status: RefundStatus;
  reason: string;
  failure_code: string | null;
  failure_message: string | null;
  requested_at: string;
  processed_at: string | null;
  created_at: string;
  updated_at: string;
  transactions: RefundTransactionResponse[];
}

export interface RefundListParams {
  order_id?: string;
  status?: RefundStatus;
  limit?: number;
  offset?: number;
}

export interface RefundListResponse {
  items: RefundResponse[];
  total: number;
  limit: number;
  offset: number;
}
