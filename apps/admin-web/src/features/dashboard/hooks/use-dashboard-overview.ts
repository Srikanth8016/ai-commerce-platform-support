import { useQuery, type UseQueryResult } from "@tanstack/react-query";

import {
  getInventorySummaryRequest,
  getLowStockInventoryRequest,
  getOrderSummaryRequest,
  getOutOfStockInventoryRequest,
  getPaymentReconciliationRequest,
  getRecentOrdersRequest,
  getRefundSummaryRequest,
} from "@/features/dashboard/api/dashboard-api";
import type {
  AdminOrderListResponse,
  InventorySummaryResponse,
  LowStockResponse,
  OrderSummaryResponse,
  ReconciliationReportResponse,
  RefundSummaryResponse,
} from "@/features/dashboard/types/dashboard.types";

export const dashboardKeys = {
  all: ["admin-dashboard"] as const,
  orderSummary: () => [...dashboardKeys.all, "order-summary"] as const,
  recentOrders: (limit: number, offset: number) =>
    [...dashboardKeys.all, "recent-orders", { limit, offset }] as const,
  inventorySummary: () => [...dashboardKeys.all, "inventory-summary"] as const,
  lowStock: (page: number, pageSize: number) =>
    [...dashboardKeys.all, "low-stock", { page, pageSize }] as const,
  outOfStock: (page: number, pageSize: number) =>
    [...dashboardKeys.all, "out-of-stock", { page, pageSize }] as const,
  refundSummary: () => [...dashboardKeys.all, "refund-summary"] as const,
  reconciliation: (staleMinutes: number) =>
    [...dashboardKeys.all, "payment-reconciliation", { staleMinutes }] as const,
};

export function useOrderSummary(enabled: boolean): UseQueryResult<OrderSummaryResponse> {
  return useQuery({
    queryKey: dashboardKeys.orderSummary(),
    queryFn: getOrderSummaryRequest,
    enabled,
    staleTime: 60_000,
  });
}

export function useRecentOrders(
  enabled: boolean,
  limit = 8,
  offset = 0,
): UseQueryResult<AdminOrderListResponse> {
  return useQuery({
    queryKey: dashboardKeys.recentOrders(limit, offset),
    queryFn: () => getRecentOrdersRequest(limit, offset),
    enabled,
    staleTime: 60_000,
  });
}

export function useInventorySummary(
  enabled: boolean,
): UseQueryResult<InventorySummaryResponse> {
  return useQuery({
    queryKey: dashboardKeys.inventorySummary(),
    queryFn: getInventorySummaryRequest,
    enabled,
    staleTime: 60_000,
  });
}

export function useLowStockAlerts(
  enabled: boolean,
  page = 1,
  pageSize = 5,
): UseQueryResult<LowStockResponse> {
  return useQuery({
    queryKey: dashboardKeys.lowStock(page, pageSize),
    queryFn: () => getLowStockInventoryRequest(page, pageSize),
    enabled,
    staleTime: 60_000,
  });
}

export function useOutOfStockAlerts(
  enabled: boolean,
  page = 1,
  pageSize = 5,
): UseQueryResult<LowStockResponse> {
  return useQuery({
    queryKey: dashboardKeys.outOfStock(page, pageSize),
    queryFn: () => getOutOfStockInventoryRequest(page, pageSize),
    enabled,
    staleTime: 60_000,
  });
}

export function useRefundSummary(enabled: boolean): UseQueryResult<RefundSummaryResponse> {
  return useQuery({
    queryKey: dashboardKeys.refundSummary(),
    queryFn: getRefundSummaryRequest,
    enabled,
    staleTime: 60_000,
  });
}

export function usePaymentReconciliation(
  enabled: boolean,
  staleMinutes = 30,
): UseQueryResult<ReconciliationReportResponse> {
  return useQuery({
    queryKey: dashboardKeys.reconciliation(staleMinutes),
    queryFn: () => getPaymentReconciliationRequest(staleMinutes),
    enabled,
    staleTime: 120_000,
    retry: false,
  });
}
