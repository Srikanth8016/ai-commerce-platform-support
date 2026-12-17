import {
  useMutation,
  useQueryClient,
  type UseMutationResult,
} from "@tanstack/react-query";

import { dashboardKeys } from "@/features/dashboard/hooks/use-dashboard-overview";
import {
  adjustStockRequest,
  receiveStockRequest,
  updateInventorySettingsRequest,
} from "@/features/inventory/api/inventory-api";
import { inventoryKeys } from "@/features/inventory/hooks/use-inventory";
import type {
  InventoryResponse,
  InventoryUpdatePayload,
  StockAdjustmentPayload,
  StockReceivePayload,
} from "@/features/inventory/types/inventory.types";
import { productKeys } from "@/features/products/hooks/use-products";

export function useAdjustStock(
  inventoryId: string,
): UseMutationResult<InventoryResponse, unknown, StockAdjustmentPayload> {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload) => adjustStockRequest(inventoryId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: inventoryKeys.all });
      void queryClient.invalidateQueries({ queryKey: dashboardKeys.all });
      void queryClient.invalidateQueries({ queryKey: productKeys.all });
    },
  });
}

export function useReceiveStock(
  inventoryId: string,
): UseMutationResult<InventoryResponse, unknown, StockReceivePayload> {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload) => receiveStockRequest(inventoryId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: inventoryKeys.all });
      void queryClient.invalidateQueries({ queryKey: dashboardKeys.all });
      void queryClient.invalidateQueries({ queryKey: productKeys.all });
    },
  });
}

export function useUpdateInventorySettings(
  inventoryId: string,
): UseMutationResult<InventoryResponse, unknown, InventoryUpdatePayload> {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload) => updateInventorySettingsRequest(inventoryId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: inventoryKeys.all });
      void queryClient.invalidateQueries({ queryKey: dashboardKeys.all });
    },
  });
}
