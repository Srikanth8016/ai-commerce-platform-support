import {
  useMutation,
  useQueryClient,
  type UseMutationResult,
} from "@tanstack/react-query";
import { toast } from "sonner";

import { cancelOrderRequest } from "@/features/orders/api/order.api";
import { orderKeys } from "@/features/orders/hooks/use-order";
import type { Order, OrderCancelRequest } from "@/features/orders/types/order.types";
import { extractApiError } from "@/lib/api-client";

interface CancelOrderVariables {
  orderId: string;
  payload?: OrderCancelRequest;
}

export function useCancelOrder(): UseMutationResult<
  Order,
  unknown,
  CancelOrderVariables
> {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ orderId, payload }: CancelOrderVariables) =>
      cancelOrderRequest(orderId, payload ?? {}),
    onSuccess: (updatedOrder) => {
      queryClient.setQueryData(orderKeys.detail(updatedOrder.id), updatedOrder);
      void queryClient.invalidateQueries({ queryKey: orderKeys.lists() });
      void queryClient.invalidateQueries({ queryKey: orderKeys.history(updatedOrder.id) });
      void queryClient.invalidateQueries({ queryKey: orderKeys.shipments(updatedOrder.id) });
      toast.success(`Order ${updatedOrder.order_number} has been cancelled.`);
    },
    onError: (error) => {
      const detail = extractApiError(error);
      toast.error(detail.message || "Unable to cancel order.");
    },
  });
}
