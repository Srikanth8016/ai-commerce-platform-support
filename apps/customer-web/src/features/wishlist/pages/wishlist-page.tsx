import * as React from "react";
import { Link } from "react-router-dom";
import { AlertCircle, Heart, RefreshCw, Trash2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useAddToCart } from "@/features/cart/hooks/use-cart-mutations";
import { WishlistItemCard } from "@/features/wishlist/components/wishlist-item";
import { useWishlist } from "@/features/wishlist/hooks/use-wishlist";
import {
  useClearWishlist,
  useRemoveWishlistItem,
} from "@/features/wishlist/hooks/use-wishlist-mutations";
import type { WishlistItem } from "@/features/wishlist/types/wishlist.types";

export function WishlistPage(): React.JSX.Element {
  const { data: wishlist, isLoading, isError, refetch } = useWishlist();
  const removeItem = useRemoveWishlistItem();
  const clearWishlist = useClearWishlist();
  const addToCart = useAddToCart();
  const [confirmClear, setConfirmClear] = React.useState(false);

  const isPending =
    removeItem.isPending || clearWishlist.isPending || addToCart.isPending;

  const handleAddToCart = (item: WishlistItem): void => {
    addToCart.mutate({
      product_id: item.product_id,
      variant_id: item.variant_id,
      quantity: 1,
    });
  };

  const handleRemoveItem = (itemId: string): void => {
    removeItem.mutate(itemId);
  };

  const handleConfirmClear = (): void => {
    clearWishlist.mutate(undefined, {
      onSuccess: () => setConfirmClear(false),
    });
  };

  if (isLoading) {
    return (
      <div className="space-y-6" aria-label="Loading wishlist">
        <Skeleton className="h-9 w-48" />
        <div className="space-y-4">
          <Skeleton className="h-28 w-full rounded-xl" />
          <Skeleton className="h-28 w-full rounded-xl" />
        </div>
      </div>
    );
  }

  if (isError || !wishlist) {
    return (
      <div
        role="alert"
        className="flex flex-col items-center justify-center rounded-xl border border-border bg-card px-6 py-16 text-center"
      >
        <AlertCircle className="h-10 w-10 text-destructive" aria-hidden="true" />
        <h1 className="mt-4 text-xl font-bold text-foreground">
          Unable to load your wishlist
        </h1>
        <p className="mt-1 max-w-md text-sm text-muted-foreground">
          There was a problem retrieving your saved items. Please try again.
        </p>
        <Button type="button" variant="outline" className="mt-5" onClick={() => void refetch()}>
          <RefreshCw className="h-4 w-4" aria-hidden="true" />
          <span>Retry</span>
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-border pb-5">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
            {wishlist.name || "Saved Items"}
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            {wishlist.item_count} {wishlist.item_count === 1 ? "saved item" : "saved items"}
          </p>
        </div>

        {wishlist.items.length > 0 ? (
          <div className="flex items-center gap-2">
            {confirmClear ? (
              <>
                <Button
                  type="button"
                  variant="destructive"
                  size="sm"
                  disabled={isPending}
                  onClick={handleConfirmClear}
                >
                  Confirm clear wishlist
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={isPending}
                  onClick={() => setConfirmClear(false)}
                >
                  Cancel
                </Button>
              </>
            ) : (
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={isPending}
                onClick={() => setConfirmClear(true)}
              >
                <Trash2 className="h-4 w-4" aria-hidden="true" />
                <span>Clear wishlist</span>
              </Button>
            )}
          </div>
        ) : null}
      </div>

      {wishlist.items.length === 0 ? (
        <div className="flex flex-col items-center justify-center rounded-xl border border-border bg-card px-6 py-16 text-center">
          <Heart className="h-12 w-12 text-muted-foreground" aria-hidden="true" />
          <h2 className="mt-4 text-xl font-semibold text-foreground">
            Your wishlist is empty
          </h2>
          <p className="mt-2 max-w-md text-sm text-muted-foreground">
            Save products you want to revisit later while browsing the catalog.
          </p>
          <Button asChild className="mt-6">
            <Link to="/products">Browse Catalog</Link>
          </Button>
        </div>
      ) : (
        <div className="space-y-4">
          {wishlist.items.map((item) => (
            <WishlistItemCard
              key={item.id}
              item={item}
              isPending={isPending}
              onAddToCart={handleAddToCart}
              onRemove={handleRemoveItem}
            />
          ))}
        </div>
      )}
    </div>
  );
}
