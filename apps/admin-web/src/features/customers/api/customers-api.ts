import type {
  AdminPaymentListResponse,
  AdminReturnListResponse,
} from "@/features/customers/types/customer.types";
import type { AdminOrderListResponse } from "@/features/orders/types/order.types";
import { apiClient } from "@/lib/api-client";

export async function listCustomerOrdersRequest(
  userId: string,
  limit = 10,
  offset = 0,
): Promise<AdminOrderListResponse> {
  const response = await apiClient.get<AdminOrderListResponse>("/admin/orders", {
    params: { user_id: userId, limit, offset },
  });
  return response.data;
}

export async function listCustomerReturnsRequest(
  userId: string,
  limit = 10,
  offset = 0,
): Promise<AdminReturnListResponse> {
  const response = await apiClient.get<AdminReturnListResponse>("/admin/returns", {
    params: { user_id: userId, limit, offset },
  });
  return response.data;
}

export async function listCustomerPaymentsRequest(
  userId: string,
  limit = 10,
  offset = 0,
): Promise<AdminPaymentListResponse> {
  const response = await apiClient.get<AdminPaymentListResponse>("/admin/payments", {
    params: { user_id: userId, limit, offset },
  });
  return response.data;
}
