export interface AdminReturnResponse {
  id: string;
  return_number: string;
  order_id: string;
  user_id: string;
  status: string;
  return_reason: string;
  requested_at: string;
  created_at: string;
  updated_at: string;
}

export interface AdminReturnListResponse {
  items: AdminReturnResponse[];
  total: number;
  limit: number;
  offset: number;
}

export interface AdminPaymentResponse {
  id: string;
  order_id: string;
  user_id: string;
  provider: string;
  amount: string | number;
  refunded_amount: string | number;
  currency: string;
  status: string;
  payment_method_type: string;
  created_at: string;
}

export interface AdminPaymentListResponse {
  items: AdminPaymentResponse[];
  total: number;
  limit: number;
  offset: number;
}
