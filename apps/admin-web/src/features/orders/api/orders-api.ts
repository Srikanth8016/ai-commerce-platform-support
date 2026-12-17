import { apiClient } from "@/lib/api-client";
import type {
  AdminOrderListParams,
  AdminOrderListResponse,
  AdminOrderResponse,
  AdminOrderStatusUpdatePayload,
} from "@/features/orders/types/order.types";

export async function listAdminOrdersRequest(
  params: AdminOrderListParams,
): Promise<AdminOrderListResponse> {
  const response = await apiClient.get<AdminOrderListResponse>("/admin/orders", {
    params,
  });
  return response.data;
}

export async function getAdminOrderRequest(orderId: string): Promise<AdminOrderResponse> {
  const response = await apiClient.get<AdminOrderResponse>(`/admin/orders/${orderId}`);
  return response.data;
}

export async function updateAdminOrderStatusRequest(
  orderId: string,
  payload: AdminOrderStatusUpdatePayload,
): Promise<AdminOrderResponse> {
  const response = await apiClient.patch<AdminOrderResponse>(
    `/admin/orders/${orderId}/status`,
    payload,
  );
  return response.data;
}
