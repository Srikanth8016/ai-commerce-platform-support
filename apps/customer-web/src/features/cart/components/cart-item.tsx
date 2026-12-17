import * as React from "react";
import { Link } from "react-router-dom";
import { Heart, Minus, Package, Plus, Trash2 } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/features/auth/hooks/use-auth";
import type { CartItem } from "@/features/cart/types/cart.types";
import { formatPrice } from "@/lib/utils";

interface CartItemRowProps {
  item: CartItem;
  isPending: boolean;
  onUpdateQuantity: (itemId: string, quantity: number) => void;
  onRemove: (itemId: string) => void;
  onMoveToWishlist: (item: CartItem) => void;
}

export function CartItemRow({
  item,
  isPending,
  onUpdateQuantity,
  onRemove,
  onMoveToWishlist,
}: CartItemRowProps): React.JSX.Element {
  const { isAuthenticated } = useAuth();

  const canDecrease = item.quantity > 1 && !isPending;
  const canIncrease =
    item.is_available && item.quantity < item.available_quantity && !isPending;

  const availabilityBadge =
    !item.is_available || item.available_quantity <= 0 ? (
      <Badge variant="destructive">Out of stock</Badge>
    ) : item.available_quantity <= 5 ? (
      <Badge variant="warning">Only {item.available_quantity} left</Badge>
    ) : (
      <Badge variant="success">In stock ({item.available_quantity})</Badge>
    );

  return (
    <article
      aria-label={item.product_name}
      className="flex flex-col gap-4 rounded-xl border border-border bg-card p-4 sm:flex-row sm:items-center sm:justify-between"
    >
      <div className="flex items-start gap-4">
        <Link
          to={`/products/${item.product_id}`}
          className="flex h-20 w-20 shrink-0 items-center justify-center rounded-lg border border-border bg-muted text-muted-foreground"
          aria-label={`View ${item.product_name}`}
        >
          <Package className="h-8 w-8 opacity-70" aria-hidden="true" />
        </Link>

        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <Link
              to={`/products/${item.product_id}`}
              className="text-base font-semibold text-foreground hover:text-accent"
            >
              {item.product_name}
            </Link>
            {availabilityBadge}
          </div>

          {item.variant_name ? (
            <p className="text-xs text-muted-foreground">Option: {item.variant_name}</p>
          ) : null}

          <div className="flex flex-wrap items-center gap-2 text-sm">
            <span className="font-medium text-foreground">
              {formatPrice(item.current_unit_price, item.currency)}
            </span>
            <span className="text-xs text-muted-foreground">each</span>
            {item.price_changed ? (
              <span className="text-xs text-warning">
                (Updated from {formatPrice(item.unit_price_snapshot, item.currency)})
              </span>
            ) : null}
          </div>

          <div className="flex flex-wrap items-center gap-3 pt-1">
            {isAuthenticated ? (
              <Button
                type="button"
                variant="ghost"
                size="sm"
                disabled={isPending}
                onClick={() => onMoveToWishlist(item)}
                className="h-auto px-2 py-1 text-xs text-muted-foreground hover:text-foreground"
              >
                <Heart className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Move to wishlist</span>
              </Button>
            ) : null}

            <Button
              type="button"
              variant="ghost"
              size="sm"
              disabled={isPending}
              onClick={() => onRemove(item.id)}
              aria-label={`Remove ${item.product_name} from cart`}
              className="h-auto px-2 py-1 text-xs text-destructive hover:bg-destructive/10 hover:text-destructive"
            >
              <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Remove</span>
            </Button>
          </div>
        </div>
      </div>

      <div className="flex items-center justify-between gap-4 border-t border-border pt-3 sm:flex-col sm:items-end sm:border-t-0 sm:pt-0">
        <div className="flex items-center rounded-md border border-input bg-card">
          <button
            type="button"
            aria-label={`Decrease quantity of ${item.product_name}`}
            disabled={!canDecrease}
            onClick={() => onUpdateQuantity(item.id, item.quantity - 1)}
            className="flex h-9 w-9 items-center justify-center text-foreground hover:bg-muted disabled:cursor-not-allowed disabled:opacity-40"
          >
            <Minus className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
          <span
            aria-label={`Quantity of ${item.product_name}`}
            className="flex h-9 min-w-10 items-center justify-center border-x border-input px-2 text-sm font-medium text-foreground"
          >
            {item.quantity}
          </span>
          <button
            type="button"
            aria-label={`Increase quantity of ${item.product_name}`}
            disabled={!canIncrease}
            onClick={() => onUpdateQuantity(item.id, item.quantity + 1)}
            className="flex h-9 w-9 items-center justify-center text-foreground hover:bg-muted disabled:cursor-not-allowed disabled:opacity-40"
          >
            <Plus className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </div>

        <p className="text-base font-bold text-foreground">
          {formatPrice(item.line_subtotal, item.currency)}
        </p>
      </div>
    </article>
  );
}
