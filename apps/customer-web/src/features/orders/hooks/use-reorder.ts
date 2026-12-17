import {
  useMutation,
  useQueryClient,
  type UseMutationResult,
} from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";

import { addCartItemRequest } from "@/features/cart/api/cart.api";
import { cartKeys } from "@/features/cart/hooks/use-cart";
import type { OrderItem } from "@/features/orders/types/order.types";
import { extractApiError } from "@/lib/api-client";

export interface ReorderResult {
  addedCount: number;
  failedItems: Array<{ name: string; reason: string }>;
}

export function useReorder(): UseMutationResult<ReorderResult, unknown, OrderItem[]> {
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  return useMutation({
    mutationFn: async (items: OrderItem[]): Promise<ReorderResult> => {
      let addedCount = 0;
      const failedItems: Array<{ name: string; reason: string }> = [];

      for (const item of items) {
        if (!item.product_id) {
          failedItems.push({
            name: item.product_name_snapshot,
            reason: "Product is no longer available in the catalog.",
          });
          continue;
        }

        try {
          await addCartItemRequest({
            product_id: item.product_id,
            variant_id: item.variant_id,
            quantity: item.quantity,
          });
          addedCount += 1;
        } catch (error) {
          const detail = extractApiError(error);
          failedItems.push({
            name: item.product_name_snapshot,
            reason: detail.message || "Unavailable or insufficient stock.",
          });
        }
      }

      return { addedCount, failedItems };
    },
    onSuccess: ({ addedCount, failedItems }) => {
      if (addedCount > 0) {
        void queryClient.invalidateQueries({ queryKey: cartKeys.all });
      }

      if (addedCount > 0 && failedItems.length === 0) {
        toast.success(
          `Added ${addedCount} ${addedCount === 1 ? "item" : "items"} to your cart.`,
        );
        navigate("/cart");
      } else if (addedCount > 0 && failedItems.length > 0) {
        toast.warning(
          `Added ${addedCount} item(s) to cart. ${failedItems.length} item(s) could not be added: ${failedItems[0].name} (${failedItems[0].reason})`,
        );
        navigate("/cart");
      } else {
        toast.error(
          failedItems[0]
            ? `Could not reorder: ${failedItems[0].name} (${failedItems[0].reason})`
            : "No items from this order could be added to your cart.",
        );
      }
    },
  });
}
