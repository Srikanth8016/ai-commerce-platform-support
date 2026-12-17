import {
  useMutation,
  useQueryClient,
  type UseMutationResult,
} from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";

import { useAuth } from "@/features/auth/hooks/use-auth";
import {
  addWishlistItemRequest,
  clearWishlistRequest,
  removeWishlistItemRequest,
} from "@/features/wishlist/api/wishlist.api";
import { wishlistKeys } from "@/features/wishlist/hooks/use-wishlist";
import type { Wishlist } from "@/features/wishlist/types/wishlist.types";
import { extractApiError } from "@/lib/api-client";

interface ToggleWishlistVariables {
  productId: string;
  variantId?: string | null;
  existingItemId?: string;
}

export function useToggleWishlist(): UseMutationResult<
  Wishlist | null,
  unknown,
  ToggleWishlistVariables
> {
  const { isAuthenticated } = useAuth();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async ({ productId, variantId, existingItemId }: ToggleWishlistVariables) => {
      if (!isAuthenticated) {
        toast.info("Please sign in to save items to your wishlist.");
        navigate("/login");
        return null;
      }

      if (existingItemId) {
        return await removeWishlistItemRequest(existingItemId);
      }

      return await addWishlistItemRequest({
        product_id: productId,
        variant_id: variantId ?? null,
      });
    },
    onSuccess: (wishlist, variables) => {
      if (!wishlist) {
        return;
      }
      queryClient.setQueryData(wishlistKeys.default(), wishlist);
      void queryClient.invalidateQueries({ queryKey: wishlistKeys.all });
      toast.success(
        variables.existingItemId ? "Removed from wishlist." : "Saved to wishlist.",
      );
    },
    onError: (error) => {
      const detail = extractApiError(error);
      toast.error(detail.message || "Unable to update wishlist.");
    },
  });
}

export function useRemoveWishlistItem(): UseMutationResult<Wishlist, unknown, string> {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (itemId: string) => removeWishlistItemRequest(itemId),
    onSuccess: (wishlist) => {
      queryClient.setQueryData(wishlistKeys.default(), wishlist);
      void queryClient.invalidateQueries({ queryKey: wishlistKeys.all });
      toast.success("Removed from wishlist.");
    },
    onError: (error) => {
      const detail = extractApiError(error);
      toast.error(detail.message || "Unable to remove item from wishlist.");
    },
  });
}

export function useClearWishlist(): UseMutationResult<Wishlist, unknown, void> {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: () => clearWishlistRequest(),
    onSuccess: (wishlist) => {
      queryClient.setQueryData(wishlistKeys.default(), wishlist);
      void queryClient.invalidateQueries({ queryKey: wishlistKeys.all });
      toast.success("Wishlist cleared.");
    },
    onError: (error) => {
      const detail = extractApiError(error);
      toast.error(detail.message || "Unable to clear wishlist.");
    },
  });
}
