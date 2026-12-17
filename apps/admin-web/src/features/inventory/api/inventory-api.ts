import { apiClient } from "@/lib/api-client";
import type {
  InventoryListParams,
  InventoryListResponse,
  InventoryResponse,
  InventorySummaryResponse,
  InventoryTransactionListResponse,
  InventoryUpdatePayload,
  LowStockResponse,
  StockAdjustmentPayload,
  StockReceivePayload,
} from "@/features/inventory/types/inventory.types";

export async function listInventoryRequest(
  params: InventoryListParams,
): Promise<InventoryListResponse> {
  const response = await apiClient.get<InventoryListResponse>("/inventory", { params });
  return response.data;
}

export async function getInventorySummaryRequest(
  warehouseCode?: string,
): Promise<InventorySummaryResponse> {
  const response = await apiClient.get<InventorySummaryResponse>("/inventory/summary", {
    params: warehouseCode ? { warehouse_code: warehouseCode } : undefined,
  });
  return response.data;
}

export async function getInventoryDetailRequest(
  inventoryId: string,
): Promise<InventoryResponse> {
  const response = await apiClient.get<InventoryResponse>(`/inventory/${inventoryId}`);
  return response.data;
}

export async function listLowStockRequest(
  page = 1,
  pageSize = 20,
  warehouseCode?: string,
): Promise<LowStockResponse> {
  const response = await apiClient.get<LowStockResponse>("/inventory/low-stock", {
    params: {
      page,
      page_size: pageSize,
      ...(warehouseCode ? { warehouse_code: warehouseCode } : {}),
    },
  });
  return response.data;
}

export async function listOutOfStockRequest(
  page = 1,
  pageSize = 20,
  warehouseCode?: string,
): Promise<LowStockResponse> {
  const response = await apiClient.get<LowStockResponse>("/inventory/out-of-stock", {
    params: {
      page,
      page_size: pageSize,
      ...(warehouseCode ? { warehouse_code: warehouseCode } : {}),
    },
  });
  return response.data;
}

export async function listInventoryTransactionsRequest(
  inventoryId: string,
  page = 1,
  pageSize = 20,
): Promise<InventoryTransactionListResponse> {
  const response = await apiClient.get<InventoryTransactionListResponse>(
    `/inventory/${inventoryId}/transactions`,
    { params: { page, page_size: pageSize } },
  );
  return response.data;
}

export async function updateInventorySettingsRequest(
  inventoryId: string,
  payload: InventoryUpdatePayload,
): Promise<InventoryResponse> {
  const response = await apiClient.patch<InventoryResponse>(
    `/inventory/${inventoryId}`,
    payload,
  );
  return response.data;
}

export async function adjustStockRequest(
  inventoryId: string,
  payload: StockAdjustmentPayload,
): Promise<InventoryResponse> {
  const response = await apiClient.post<InventoryResponse>(
    `/inventory/${inventoryId}/adjust`,
    payload,
  );
  return response.data;
}

export async function receiveStockRequest(
  inventoryId: string,
  payload: StockReceivePayload,
): Promise<InventoryResponse> {
  const response = await apiClient.post<InventoryResponse>(
    `/inventory/${inventoryId}/receive`,
    payload,
  );
  return response.data;
}
