import { apiClient } from "@/lib/api-client";
import type {
  CustomerShipment,
  CustomerTrackingEvent,
  Order,
  OrderCancelRequest,
  OrderListParams,
  OrderListResponse,
  OrderStatusHistoryEntry,
  RefundListResponse,
} from "@/features/orders/types/order.types";

export async function getOrderByIdRequest(orderId: string): Promise<Order> {
  const response = await apiClient.get<Order>(`/orders/${orderId}`);
  return response.data;
}

export async function listOrdersRequest(
  params: OrderListParams = {},
): Promise<OrderListResponse> {
  const cleaned: Record<string, unknown> = {};
  if (params.status) cleaned.status = params.status;
  if (params.limit !== undefined) cleaned.limit = params.limit;
  if (params.offset !== undefined) cleaned.offset = params.offset;

  const response = await apiClient.get<OrderListResponse>("/orders", {
    params: cleaned,
  });
  return response.data;
}

export async function cancelOrderRequest(
  orderId: string,
  payload: OrderCancelRequest = {},
): Promise<Order> {
  const response = await apiClient.post<Order>(`/orders/${orderId}/cancel`, payload);
  return response.data;
}

export async function getOrderHistoryRequest(
  orderId: string,
): Promise<OrderStatusHistoryEntry[]> {
  const response = await apiClient.get<OrderStatusHistoryEntry[]>(
    `/orders/${orderId}/history`,
  );
  return response.data;
}

export async function listOrderShipmentsRequest(
  orderId: string,
): Promise<CustomerShipment[]> {
  const response = await apiClient.get<CustomerShipment[]>(
    `/shipments/order/${orderId}`,
  );
  return response.data;
}

export async function getShipmentTrackingRequest(
  shipmentId: string,
): Promise<CustomerTrackingEvent[]> {
  const response = await apiClient.get<CustomerTrackingEvent[]>(
    `/shipments/${shipmentId}/tracking`,
  );
  return response.data;
}

export async function listMyRefundsRequest(
  params: { limit?: number; offset?: number } = {},
): Promise<RefundListResponse> {
  const response = await apiClient.get<RefundListResponse>("/refunds", { params });
  return response.data;
}
