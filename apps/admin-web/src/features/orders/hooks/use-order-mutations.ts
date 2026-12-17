import {
  useMutation,
  useQueryClient,
  type UseMutationResult,
} from "@tanstack/react-query";

import { dashboardKeys } from "@/features/dashboard/hooks/use-dashboard-overview";
import { shipmentKeys } from "@/features/fulfilment/hooks/use-shipments";
import { updateAdminOrderStatusRequest } from "@/features/orders/api/orders-api";
import { orderKeys } from "@/features/orders/hooks/use-orders";
import type {
  AdminOrderResponse,
  AdminOrderStatusUpdatePayload,
} from "@/features/orders/types/order.types";

export function useUpdateOrderStatus(
  orderId: string,
): UseMutationResult<AdminOrderResponse, unknown, AdminOrderStatusUpdatePayload> {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload) => updateAdminOrderStatusRequest(orderId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: orderKeys.all });
      void queryClient.invalidateQueries({ queryKey: orderKeys.detail(orderId) });
      void queryClient.invalidateQueries({ queryKey: shipmentKeys.byOrder(orderId) });
      void queryClient.invalidateQueries({ queryKey: dashboardKeys.all });
    },
  });
}
