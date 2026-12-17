import { useQuery, type UseQueryResult } from "@tanstack/react-query";

import {
  getInventoryDetailRequest,
  getInventorySummaryRequest,
  listInventoryRequest,
  listInventoryTransactionsRequest,
  listLowStockRequest,
  listOutOfStockRequest,
} from "@/features/inventory/api/inventory-api";
import type {
  InventoryListParams,
  InventoryListResponse,
  InventoryResponse,
  InventorySummaryResponse,
  InventoryTransactionListResponse,
  LowStockResponse,
} from "@/features/inventory/types/inventory.types";

export const inventoryKeys = {
  all: ["admin-inventory"] as const,
  list: (params: InventoryListParams) => [...inventoryKeys.all, "list", params] as const,
  summary: (warehouseCode?: string) =>
    [...inventoryKeys.all, "summary", { warehouseCode: warehouseCode ?? null }] as const,
  detail: (inventoryId: string) =>
    [...inventoryKeys.all, "detail", inventoryId] as const,
  transactions: (inventoryId: string, page: number, pageSize: number) =>
    [...inventoryKeys.all, "transactions", inventoryId, { page, pageSize }] as const,
  lowStock: (page: number, pageSize: number, warehouseCode?: string) =>
    [...inventoryKeys.all, "low-stock", { page, pageSize, warehouseCode }] as const,
  outOfStock: (page: number, pageSize: number, warehouseCode?: string) =>
    [...inventoryKeys.all, "out-of-stock", { page, pageSize, warehouseCode }] as const,
};

export function useInventoryList(
  params: InventoryListParams,
  enabled = true,
): UseQueryResult<InventoryListResponse> {
  return useQuery({
    queryKey: inventoryKeys.list(params),
    queryFn: () => listInventoryRequest(params),
    enabled,
    staleTime: 30_000,
  });
}

export function useInventorySummary(
  warehouseCode?: string,
  enabled = true,
): UseQueryResult<InventorySummaryResponse> {
  return useQuery({
    queryKey: inventoryKeys.summary(warehouseCode),
    queryFn: () => getInventorySummaryRequest(warehouseCode),
    enabled,
    staleTime: 30_000,
  });
}

export function useInventoryDetail(
  inventoryId: string | undefined,
  enabled = true,
): UseQueryResult<InventoryResponse> {
  return useQuery({
    queryKey: inventoryKeys.detail(inventoryId ?? ""),
    queryFn: () => getInventoryDetailRequest(inventoryId as string),
    enabled: Boolean(inventoryId) && enabled,
    staleTime: 30_000,
  });
}

export function useInventoryTransactions(
  inventoryId: string | undefined,
  page = 1,
  pageSize = 20,
  enabled = true,
): UseQueryResult<InventoryTransactionListResponse> {
  return useQuery({
    queryKey: inventoryKeys.transactions(inventoryId ?? "", page, pageSize),
    queryFn: () =>
      listInventoryTransactionsRequest(inventoryId as string, page, pageSize),
    enabled: Boolean(inventoryId) && enabled,
    staleTime: 30_000,
  });
}

export function useLowStockList(
  page = 1,
  pageSize = 20,
  warehouseCode?: string,
  enabled = true,
): UseQueryResult<LowStockResponse> {
  return useQuery({
    queryKey: inventoryKeys.lowStock(page, pageSize, warehouseCode),
    queryFn: () => listLowStockRequest(page, pageSize, warehouseCode),
    enabled,
    staleTime: 30_000,
  });
}

export function useOutOfStockList(
  page = 1,
  pageSize = 20,
  warehouseCode?: string,
  enabled = true,
): UseQueryResult<LowStockResponse> {
  return useQuery({
    queryKey: inventoryKeys.outOfStock(page, pageSize, warehouseCode),
    queryFn: () => listOutOfStockRequest(page, pageSize, warehouseCode),
    enabled,
    staleTime: 30_000,
  });
}
