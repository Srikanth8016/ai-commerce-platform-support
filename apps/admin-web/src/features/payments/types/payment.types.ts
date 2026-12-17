export type PaymentStatus =
  | "created"
  | "pending"
  | "requires_action"
  | "authorized"
  | "captured"
  | "failed"
  | "cancelled"
  | "partially_refunded"
  | "refunded";

export interface PaymentTransactionResponse {
  id: string;
  payment_id: string;
  provider_transaction_id: string | null;
  transaction_type: string;
  amount: string | number;
  currency: string;
  status: string;
  provider_response_reference: string | null;
  failure_code: string | null;
  created_at: string;
}

export interface PaymentResponse {
  id: string;
  order_id: string;
  user_id: string;
  provider: string;
  provider_payment_id: string | null;
  provider_order_id: string | null;
  amount: string | number;
  refunded_amount: string | number;
  currency: string;
  status: PaymentStatus;
  payment_method_type: string;
  failure_code: string | null;
  failure_message: string | null;
  authorized_at: string | null;
  captured_at: string | null;
  failed_at: string | null;
  created_at: string;
  updated_at: string;
  transactions: PaymentTransactionResponse[];
}

export interface PaymentListParams {
  order_id?: string;
  user_id?: string;
  status?: PaymentStatus;
  provider?: string;
  limit?: number;
  offset?: number;
}

export interface PaymentListResponse {
  items: PaymentResponse[];
  total: number;
  limit: number;
  offset: number;
}

export interface ReconciliationMismatchItem {
  category: string;
  payment_id: string | null;
  order_id: string | null;
  provider: string;
  provider_payment_id: string | null;
  local_status: string | null;
  provider_status: string | null;
  detail: string;
}

export interface ReconciliationReportResponse {
  generated_at: string;
  provider_captured_local_pending: ReconciliationMismatchItem[];
  local_captured_provider_failed: ReconciliationMismatchItem[];
  duplicate_provider_payment_ids: Array<Record<string, unknown>>;
  unprocessed_webhook_events: number;
  stale_pending_payments: number;
  total_discrepancies: number;
}
