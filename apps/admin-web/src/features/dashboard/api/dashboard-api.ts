import { apiClient } from "@/lib/api-client";
import type {
  AdminOrderListResponse,
  InventorySummaryResponse,
  LowStockResponse,
  OrderSummaryResponse,
  ReconciliationReportResponse,
  RefundSummaryResponse,
} from "@/features/dashboard/types/dashboard.types";

export async function getOrderSummaryRequest(): Promise<OrderSummaryResponse> {
  const response = await apiClient.get<OrderSummaryResponse>("/admin/orders/summary");
  return response.data;
}

export async function getRecentOrdersRequest(
  limit = 8,
  offset = 0,
): Promise<AdminOrderListResponse> {
  const response = await apiClient.get<AdminOrderListResponse>("/admin/orders", {
    params: { limit, offset },
  });
  return response.data;
}

export async function getInventorySummaryRequest(): Promise<InventorySummaryResponse> {
  const response = await apiClient.get<InventorySummaryResponse>("/inventory/summary");
  return response.data;
}

export async function getLowStockInventoryRequest(
  page = 1,
  pageSize = 5,
): Promise<LowStockResponse> {
  const response = await apiClient.get<LowStockResponse>("/inventory/low-stock", {
    params: { page, page_size: pageSize },
  });
  return response.data;
}

export async function getOutOfStockInventoryRequest(
  page = 1,
  pageSize = 5,
): Promise<LowStockResponse> {
  const response = await apiClient.get<LowStockResponse>("/inventory/out-of-stock", {
    params: { page, page_size: pageSize },
  });
  return response.data;
}

export async function getRefundSummaryRequest(): Promise<RefundSummaryResponse> {
  const response = await apiClient.get<RefundSummaryResponse>("/admin/refunds", {
    params: { limit: 1, offset: 0 },
  });
  return response.data;
}

export async function getPaymentReconciliationRequest(
  stalePendingMinutes = 30,
): Promise<ReconciliationReportResponse> {
  const response = await apiClient.get<ReconciliationReportResponse>(
    "/admin/payments/reconciliation",
    { params: { stale_pending_minutes: stalePendingMinutes } },
  );
  return response.data;
}
