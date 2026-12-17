export type PaymentAttemptStatus =
  | "created"
  | "pending"
  | "requires_action"
  | "authorized"
  | "captured"
  | "failed"
  | "cancelled"
  | "partially_refunded"
  | "refunded";

export interface PaymentIntentCreateRequest {
  order_id: string;
  payment_method_type: string;
  idempotency_key: string;
}

export interface PaymentTransaction {
  id: string;
  payment_id: string;
  provider_transaction_id: string | null;
  transaction_type: string;
  amount: string;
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
  amount: string;
  refunded_amount: string;
  currency: string;
  status: PaymentAttemptStatus;
  payment_method_type: string;
  client_token: string | null;
  failure_code: string | null;
  failure_message: string | null;
  authorized_at: string | null;
  captured_at: string | null;
  failed_at: string | null;
  created_at: string;
  updated_at: string;
  transactions: PaymentTransaction[];
}
