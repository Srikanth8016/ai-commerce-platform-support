import { useMutation, useQueryClient, type UseMutationResult } from "@tanstack/react-query";
import { toast } from "sonner";

import { cartKeys } from "@/features/cart/hooks/use-cart";
import {
  authorizePaymentRequest,
  capturePaymentRequest,
  checkoutOrderRequest,
  createPaymentIntentRequest,
} from "@/features/checkout/api/checkout.api";
import { orderKeys } from "@/features/orders/hooks/use-order";
import type { CheckoutRequest, Order } from "@/features/orders/types/order.types";
import { extractApiError } from "@/lib/api-client";

export interface PlaceOrderVariables {
  checkoutPayload: CheckoutRequest;
  paymentMode: "card_sandbox" | "pay_later";
}

export interface PlaceOrderResult {
  order: Order;
  paymentCompleted: boolean;
}

export function generateIdempotencyKey(prefix = "chk"): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return `${prefix}-${crypto.randomUUID()}`;
  }
  return `${prefix}-${Date.now()}-${Math.random().toString(16).slice(2, 10)}`;
}

async function runSandboxPaymentFlow(orderId: string): Promise<boolean> {
  const intent = await createPaymentIntentRequest({
    order_id: orderId,
    payment_method_type: "card",
    idempotency_key: generateIdempotencyKey("pay"),
  });
  if (intent.status === "captured") {
    return true;
  }
  const authorized =
    intent.status === "authorized"
      ? intent
      : await authorizePaymentRequest(intent.id);
  const captured = await capturePaymentRequest(authorized.id);
  return captured.status === "captured";
}

export function usePlaceOrder(): UseMutationResult<
  PlaceOrderResult,
  unknown,
  PlaceOrderVariables
> {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async ({ checkoutPayload, paymentMode }: PlaceOrderVariables) => {
      const order = await checkoutOrderRequest(checkoutPayload);

      // Invalidate cart & order caches as soon as the backend creates the order.
      queryClient.setQueryData(orderKeys.detail(order.id), order);
      void queryClient.invalidateQueries({ queryKey: cartKeys.all });
      void queryClient.invalidateQueries({ queryKey: orderKeys.lists() });

      if (paymentMode === "card_sandbox") {
        try {
          const paymentCompleted = await runSandboxPaymentFlow(order.id);
          void queryClient.invalidateQueries({ queryKey: orderKeys.detail(order.id) });
          void queryClient.invalidateQueries({ queryKey: orderKeys.payments(order.id) });
          return { order, paymentCompleted };
        } catch (paymentError) {
          const detail = extractApiError(paymentError);
          toast.warning(
            detail.message ||
              "Order placed, but payment was not completed. You can retry payment on your order page.",
          );
          return { order, paymentCompleted: false };
        }
      }

      return { order, paymentCompleted: false };
    },
    onSuccess: ({ order, paymentCompleted }) => {
      if (paymentCompleted) {
        toast.success(`Order ${order.order_number} placed and payment confirmed!`);
      } else {
        toast.success(`Order ${order.order_number} placed!`);
      }
    },
    onError: (error) => {
      const detail = extractApiError(error);
      toast.error(detail.message || "Unable to place order. Please review your details.");
    },
  });
}

export function useCompleteOrderPayment(): UseMutationResult<boolean, unknown, string> {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (orderId: string) => runSandboxPaymentFlow(orderId),
    onSuccess: (_completed, orderId) => {
      void queryClient.invalidateQueries({ queryKey: orderKeys.detail(orderId) });
      void queryClient.invalidateQueries({ queryKey: orderKeys.payments(orderId) });
      toast.success("Payment completed successfully.");
    },
    onError: (error) => {
      const detail = extractApiError(error);
      toast.error(detail.message || "Payment could not be completed.");
    },
  });
}
