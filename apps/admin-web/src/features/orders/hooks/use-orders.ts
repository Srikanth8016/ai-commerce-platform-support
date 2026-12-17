import { useQuery, type UseQueryResult } from "@tanstack/react-query";

import {
  getAdminOrderRequest,
  listAdminOrdersRequest,
} from "@/features/orders/api/orders-api";
import type {
  AdminOrderListParams,
  AdminOrderListResponse,
  AdminOrderResponse,
} from "@/features/orders/types/order.types";

export const orderKeys = {
  all: ["admin-orders"] as const,
  list: (params: AdminOrderListParams) => [...orderKeys.all, "list", params] as const,
  detail: (orderId: string) => [...orderKeys.all, "detail", orderId] as const,
};

export function useAdminOrders(
  params: AdminOrderListParams,
  enabled = true,
): UseQueryResult<AdminOrderListResponse> {
  return useQuery({
    queryKey: orderKeys.list(params),
    queryFn: () => listAdminOrdersRequest(params),
    enabled,
    staleTime: 30_000,
  });
}

export function useAdminOrderDetail(
  orderId: string | undefined,
  enabled = true,
): UseQueryResult<AdminOrderResponse> {
  return useQuery({
    queryKey: orderKeys.detail(orderId ?? ""),
    queryFn: () => getAdminOrderRequest(orderId as string),
    enabled: Boolean(orderId) && enabled,
    staleTime: 30_000,
  });
}
