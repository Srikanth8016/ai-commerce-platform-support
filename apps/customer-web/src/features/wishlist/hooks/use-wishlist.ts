import { useQuery, type UseQueryResult } from "@tanstack/react-query";

import { useAuth } from "@/features/auth/hooks/use-auth";
import { getDefaultWishlistRequest } from "@/features/wishlist/api/wishlist.api";
import type { Wishlist } from "@/features/wishlist/types/wishlist.types";

export const wishlistKeys = {
  all: ["wishlist"] as const,
  default: () => [...wishlistKeys.all, "default"] as const,
};

export function useWishlist(): UseQueryResult<Wishlist> {
  const { isAuthenticated } = useAuth();

  return useQuery({
    queryKey: wishlistKeys.default(),
    queryFn: getDefaultWishlistRequest,
    enabled: isAuthenticated,
    staleTime: 60_000,
    retry: false,
  });
}

export {
  useClearWishlist,
  useRemoveWishlistItem,
  useToggleWishlist,
} from "@/features/wishlist/hooks/use-wishlist-mutations";
