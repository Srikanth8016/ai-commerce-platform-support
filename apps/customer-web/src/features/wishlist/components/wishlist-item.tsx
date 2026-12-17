import * as React from "react";
import { Link } from "react-router-dom";
import { Package, ShoppingCart, Trash2 } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { WishlistItem } from "@/features/wishlist/types/wishlist.types";
import { formatPrice } from "@/lib/utils";

interface WishlistItemCardProps {
  item: WishlistItem;
  isPending: boolean;
  onAddToCart: (item: WishlistItem) => void;
  onRemove: (itemId: string) => void;
}

export function WishlistItemCard({
  item,
  isPending,
  onAddToCart,
  onRemove,
}: WishlistItemCardProps): React.JSX.Element {
  const isAvailable = item.is_product_active && item.is_in_stock && item.available_quantity > 0;

  return (
    <article
      aria-label={item.product_name}
      className="flex flex-col justify-between gap-4 rounded-xl border border-border bg-card p-4 sm:flex-row sm:items-center"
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
            <Badge variant={isAvailable ? "success" : "destructive"}>
              {isAvailable ? `In stock (${item.available_quantity})` : "Out of stock"}
            </Badge>
          </div>

          {item.variant_name ? (
            <p className="text-xs text-muted-foreground">Option: {item.variant_name}</p>
          ) : null}

          <p className="text-base font-bold text-foreground">
            {formatPrice(item.current_unit_price, item.currency)}
          </p>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2 border-t border-border pt-3 sm:border-t-0 sm:pt-0">
        <Button
          type="button"
          size="sm"
          disabled={!isAvailable || isPending}
          onClick={() => onAddToCart(item)}
        >
          <ShoppingCart className="h-4 w-4" aria-hidden="true" />
          <span>Add to cart</span>
        </Button>

        <Button
          type="button"
          variant="outline"
          size="sm"
          disabled={isPending}
          onClick={() => onRemove(item.id)}
          aria-label={`Remove ${item.product_name} from wishlist`}
        >
          <Trash2 className="h-4 w-4 text-destructive" aria-hidden="true" />
          <span>Remove</span>
        </Button>
      </div>
    </article>
  );
}
