import { useQuery, type UseQueryResult } from "@tanstack/react-query";

import { listOrderPaymentsRequest } from "@/features/checkout/api/checkout.api";
import type { PaymentResponse } from "@/features/checkout/types/payment.types";
import {
  getOrderByIdRequest,
  getOrderHistoryRequest,
  listMyRefundsRequest,
} from "@/features/orders/api/order.api";
import type {
  Order,
  OrderListParams,
  OrderStatusHistoryEntry,
  RefundListResponse,
} from "@/features/orders/types/order.types";

export const orderKeys = {
  all: ["orders"] as const,
  lists: () => [...orderKeys.all, "list"] as const,
  list: (params: OrderListParams) => [...orderKeys.lists(), params] as const,
  details: () => [...orderKeys.all, "detail"] as const,
  detail: (orderId: string) => [...orderKeys.details(), orderId] as const,
  payments: (orderId: string) => [...orderKeys.detail(orderId), "payments"] as const,
  history: (orderId: string) => [...orderKeys.detail(orderId), "history"] as const,
  shipments: (orderId: string) => [...orderKeys.detail(orderId), "shipments"] as const,
  refunds: () => [...orderKeys.all, "refunds"] as const,
};

export function useOrder(orderId: string | undefined): UseQueryResult<Order> {
  return useQuery({
    queryKey: orderKeys.detail(orderId ?? ""),
    queryFn: () => getOrderByIdRequest(orderId ?? ""),
    enabled: Boolean(orderId),
    retry: false,
  });
}

export function useOrderPayments(
  orderId: string | undefined,
): UseQueryResult<PaymentResponse[]> {
  return useQuery({
    queryKey: orderKeys.payments(orderId ?? ""),
    queryFn: () => listOrderPaymentsRequest(orderId ?? ""),
    enabled: Boolean(orderId),
    retry: false,
  });
}

export function useOrderHistory(
  orderId: string | undefined,
): UseQueryResult<OrderStatusHistoryEntry[]> {
  return useQuery({
    queryKey: orderKeys.history(orderId ?? ""),
    queryFn: () => getOrderHistoryRequest(orderId ?? ""),
    enabled: Boolean(orderId),
    retry: false,
  });
}

export function useMyRefunds(enabled = true): UseQueryResult<RefundListResponse> {
  return useQuery({
    queryKey: orderKeys.refunds(),
    queryFn: () => listMyRefundsRequest({ limit: 50, offset: 0 }),
    enabled,
    retry: false,
  });
}
