import {
  useMutation,
  useQueryClient,
  type UseMutationResult,
} from "@tanstack/react-query";
import { isAxiosError } from "axios";
import { toast } from "sonner";

import {
  addCartItemRequest,
  clearCartRequest,
  removeCartItemRequest,
  updateCartItemRequest,
} from "@/features/cart/api/cart.api";
import { cartKeys } from "@/features/cart/hooks/use-cart";
import type { AddCartItemPayload, Cart } from "@/features/cart/types/cart.types";
import { addWishlistItemRequest } from "@/features/wishlist/api/wishlist.api";
import { wishlistKeys } from "@/features/wishlist/hooks/use-wishlist";
import { extractApiError } from "@/lib/api-client";

export function useAddToCart(): UseMutationResult<Cart, unknown, AddCartItemPayload> {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (payload: AddCartItemPayload) => addCartItemRequest(payload),
    onSuccess: (cart) => {
      queryClient.setQueryData(cartKeys.detail(), cart);
      void queryClient.invalidateQueries({ queryKey: cartKeys.summary() });
      toast.success("Added to cart.");
    },
    onError: (error) => {
      const detail = extractApiError(error);
      toast.error(detail.message || "Unable to add item to cart.");
    },
  });
}

export function useUpdateCartItem(): UseMutationResult<
  Cart,
  unknown,
  { itemId: string; quantity: number }
> {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ itemId, quantity }) => updateCartItemRequest(itemId, { quantity }),
    onSuccess: (cart) => {
      queryClient.setQueryData(cartKeys.detail(), cart);
      void queryClient.invalidateQueries({ queryKey: cartKeys.summary() });
      toast.success("Cart updated.");
    },
    onError: (error) => {
      const detail = extractApiError(error);
      toast.error(detail.message || "Unable to update item quantity.");
    },
  });
}

export function useRemoveCartItem(): UseMutationResult<Cart, unknown, string> {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (itemId: string) => removeCartItemRequest(itemId),
    onSuccess: (cart) => {
      queryClient.setQueryData(cartKeys.detail(), cart);
      void queryClient.invalidateQueries({ queryKey: cartKeys.summary() });
      toast.success("Item removed from cart.");
    },
    onError: (error) => {
      const detail = extractApiError(error);
      toast.error(detail.message || "Unable to remove item from cart.");
    },
  });
}

export function useClearCart(): UseMutationResult<Cart, unknown, void> {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: () => clearCartRequest(),
    onSuccess: (cart) => {
      queryClient.setQueryData(cartKeys.detail(), cart);
      void queryClient.invalidateQueries({ queryKey: cartKeys.summary() });
      toast.success("Shopping cart cleared.");
    },
    onError: (error) => {
      const detail = extractApiError(error);
      toast.error(detail.message || "Unable to clear cart.");
    },
  });
}

export function useMoveCartItemToWishlist(): UseMutationResult<
  Cart,
  unknown,
  { itemId: string; productId: string; variantId?: string | null }
> {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async ({ itemId, productId, variantId }) => {
      try {
        await addWishlistItemRequest({
          product_id: productId,
          variant_id: variantId ?? null,
        });
      } catch (error) {
        // 409 means the item is already saved in the wishlist; still remove from cart.
        if (!isAxiosError(error) || error.response?.status !== 409) {
          throw error;
        }
      }
      return await removeCartItemRequest(itemId);
    },
    onSuccess: (cart) => {
      queryClient.setQueryData(cartKeys.detail(), cart);
      void queryClient.invalidateQueries({ queryKey: cartKeys.summary() });
      void queryClient.invalidateQueries({ queryKey: wishlistKeys.all });
      toast.success("Moved item to wishlist.");
    },
    onError: (error) => {
      const detail = extractApiError(error);
      toast.error(detail.message || "Unable to move item to wishlist.");
    },
  });
}
