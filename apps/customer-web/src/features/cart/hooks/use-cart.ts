import { useQuery, type UseQueryResult } from "@tanstack/react-query";

import { getCartRequest, getCartSummaryRequest } from "@/features/cart/api/cart.api";
import type { Cart, CartSummary } from "@/features/cart/types/cart.types";

export const cartKeys = {
  all: ["cart"] as const,
  summary: () => [...cartKeys.all, "summary"] as const,
  detail: () => [...cartKeys.all, "detail"] as const,
};

export function useCartSummary(): UseQueryResult<CartSummary> {
  return useQuery({
    queryKey: cartKeys.summary(),
    queryFn: getCartSummaryRequest,
    staleTime: 30_000,
    retry: false,
  });
}

export function useCart(): UseQueryResult<Cart> {
  return useQuery({
    queryKey: cartKeys.detail(),
    queryFn: getCartRequest,
    staleTime: 30_000,
    retry: false,
  });
}

export { useAddToCart } from "@/features/cart/hooks/use-cart-mutations";
