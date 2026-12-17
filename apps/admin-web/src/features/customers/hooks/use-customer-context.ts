import { useQuery, type UseQueryResult } from "@tanstack/react-query";

import {
  listCustomerOrdersRequest,
  listCustomerPaymentsRequest,
  listCustomerReturnsRequest,
} from "@/features/customers/api/customers-api";
import type {
  AdminPaymentListResponse,
  AdminReturnListResponse,
} from "@/features/customers/types/customer.types";
import type { AdminOrderListResponse } from "@/features/orders/types/order.types";

export const customerKeys = {
  all: ["admin-customers"] as const,
  orders: (userId: string, limit: number, offset: number) =>
    [...customerKeys.all, "orders", userId, { limit, offset }] as const,
  returns: (userId: string, limit: number, offset: number) =>
    [...customerKeys.all, "returns", userId, { limit, offset }] as const,
  payments: (userId: string, limit: number, offset: number) =>
    [...customerKeys.all, "payments", userId, { limit, offset }] as const,
};

export function useCustomerOrders(
  userId: string | undefined,
  enabled: boolean,
  limit = 10,
  offset = 0,
): UseQueryResult<AdminOrderListResponse> {
  return useQuery({
    queryKey: customerKeys.orders(userId ?? "", limit, offset),
    queryFn: () => listCustomerOrdersRequest(userId as string, limit, offset),
    enabled: Boolean(userId) && enabled,
    staleTime: 30_000,
  });
}

export function useCustomerReturns(
  userId: string | undefined,
  enabled: boolean,
  limit = 10,
  offset = 0,
): UseQueryResult<AdminReturnListResponse> {
  return useQuery({
    queryKey: customerKeys.returns(userId ?? "", limit, offset),
    queryFn: () => listCustomerReturnsRequest(userId as string, limit, offset),
    enabled: Boolean(userId) && enabled,
    staleTime: 30_000,
  });
}

export function useCustomerPayments(
  userId: string | undefined,
  enabled: boolean,
  limit = 10,
  offset = 0,
): UseQueryResult<AdminPaymentListResponse> {
  return useQuery({
    queryKey: customerKeys.payments(userId ?? "", limit, offset),
    queryFn: () => listCustomerPaymentsRequest(userId as string, limit, offset),
    enabled: Boolean(userId) && enabled,
    staleTime: 30_000,
  });
}
