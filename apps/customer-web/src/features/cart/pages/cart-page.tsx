import * as React from "react";
import { useNavigate } from "react-router-dom";
import { AlertCircle, RefreshCw, Trash2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { CartItemRow } from "@/features/cart/components/cart-item";
import { CartSummaryCard } from "@/features/cart/components/cart-summary";
import { EmptyCart } from "@/features/cart/components/empty-cart";
import { useCart } from "@/features/cart/hooks/use-cart";
import {
  useClearCart,
  useMoveCartItemToWishlist,
  useRemoveCartItem,
  useUpdateCartItem,
} from "@/features/cart/hooks/use-cart-mutations";
import type { CartItem } from "@/features/cart/types/cart.types";

export function CartPage(): React.JSX.Element {
  const navigate = useNavigate();
  const { data: cart, isLoading, isError, refetch } = useCart();
  const updateItem = useUpdateCartItem();
  const removeItem = useRemoveCartItem();
  const clearCart = useClearCart();
  const moveToWishlist = useMoveCartItemToWishlist();
  const [confirmClear, setConfirmClear] = React.useState(false);

  const isMutating =
    updateItem.isPending ||
    removeItem.isPending ||
    clearCart.isPending ||
    moveToWishlist.isPending;

  const handleUpdateQuantity = (itemId: string, quantity: number): void => {
    if (quantity < 1) return;
    updateItem.mutate({ itemId, quantity });
  };

  const handleRemoveItem = (itemId: string): void => {
    removeItem.mutate(itemId);
  };

  const handleMoveToWishlist = (item: CartItem): void => {
    moveToWishlist.mutate({
      itemId: item.id,
      productId: item.product_id,
      variantId: item.variant_id,
    });
  };

  const handleConfirmClear = (): void => {
    clearCart.mutate(undefined, {
      onSuccess: () => setConfirmClear(false),
    });
  };

  if (isLoading) {
    return (
      <div className="space-y-6" aria-label="Loading shopping cart">
        <Skeleton className="h-9 w-56" />
        <div className="grid gap-8 lg:grid-cols-[1fr_340px]">
          <div className="space-y-4">
            <Skeleton className="h-28 w-full rounded-xl" />
            <Skeleton className="h-28 w-full rounded-xl" />
          </div>
          <Skeleton className="h-64 w-full rounded-xl" />
        </div>
      </div>
    );
  }

  if (isError || !cart) {
    return (
      <div
        role="alert"
        className="flex flex-col items-center justify-center rounded-xl border border-border bg-card px-6 py-16 text-center"
      >
        <AlertCircle className="h-10 w-10 text-destructive" aria-hidden="true" />
        <h1 className="mt-4 text-xl font-bold text-foreground">
          Unable to load your shopping cart
        </h1>
        <p className="mt-1 max-w-md text-sm text-muted-foreground">
          There was a problem retrieving your cart items. Please try again.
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
            Shopping Cart
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            {cart.total_quantity} {cart.total_quantity === 1 ? "item" : "items"} in your cart
          </p>
        </div>

        {cart.items.length > 0 ? (
          <div className="flex items-center gap-2">
            {confirmClear ? (
              <>
                <Button
                  type="button"
                  variant="destructive"
                  size="sm"
                  disabled={isMutating}
                  onClick={handleConfirmClear}
                >
                  Confirm clear cart
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={isMutating}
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
                disabled={isMutating}
                onClick={() => setConfirmClear(true)}
              >
                <Trash2 className="h-4 w-4" aria-hidden="true" />
                <span>Clear cart</span>
              </Button>
            )}
          </div>
        ) : null}
      </div>

      {cart.items.length === 0 ? (
        <EmptyCart />
      ) : (
        <div className="grid gap-8 lg:grid-cols-[1fr_340px]">
          <div className="space-y-4">
            {cart.items.map((item) => (
              <CartItemRow
                key={item.id}
                item={item}
                isPending={isMutating}
                onUpdateQuantity={handleUpdateQuantity}
                onRemove={handleRemoveItem}
                onMoveToWishlist={handleMoveToWishlist}
              />
            ))}
          </div>

          <CartSummaryCard
            cart={cart}
            onProceedToCheckout={() => navigate("/checkout")}
          />
        </div>
      )}
    </div>
  );
}
