import * as React from "react";
import { Link } from "react-router-dom";
import { Heart, Package, ShoppingCart, Star } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useAddToCart } from "@/features/cart/hooks/use-cart";
import type { Product } from "@/features/products/types/product.types";
import { useToggleWishlist, useWishlist } from "@/features/wishlist/hooks/use-wishlist";
import { cn, formatPrice, parseDecimal } from "@/lib/utils";

interface ProductCardProps {
  product: Product;
}

export function ProductCard({ product }: ProductCardProps): React.JSX.Element {
  const addToCart = useAddToCart();
  const { data: wishlist } = useWishlist();
  const toggleWishlist = useToggleWishlist();

  const primaryImage =
    product.images.find((img) => img.is_primary) ?? product.images[0] ?? null;

  const basePrice = parseDecimal(product.base_price);
  const salePrice = product.sale_price !== null ? parseDecimal(product.sale_price) : null;
  const hasDiscount = salePrice !== null && salePrice < basePrice && basePrice > 0;
  const displayPrice = hasDiscount ? salePrice : basePrice;
  const discountPct = hasDiscount
    ? Math.round(((basePrice - salePrice) / basePrice) * 100)
    : 0;

  const averageRating = parseDecimal(product.average_rating);
  const isAvailable = product.is_active && product.status === "active";

  const savedWishlistItem = wishlist?.items.find(
    (item) => item.product_id === product.id && item.variant_id === null,
  );
  const isWishlisted = Boolean(savedWishlistItem);

  const handleAddToCart = (): void => {
    addToCart.mutate({
      product_id: product.id,
      quantity: 1,
    });
  };

  const handleToggleWishlist = (): void => {
    toggleWishlist.mutate({
      productId: product.id,
      existingItemId: savedWishlistItem?.id,
    });
  };

  return (
    <article className="group flex flex-col overflow-hidden rounded-xl border border-border bg-card transition-shadow hover:shadow-sm">
      <div className="relative aspect-square w-full overflow-hidden bg-muted">
        <Link to={`/products/${product.id}`} className="block h-full w-full">
          {primaryImage ? (
            <img
              src={primaryImage.image_url}
              alt={primaryImage.alt_text || product.name}
              loading="lazy"
              className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-105"
            />
          ) : (
            <div className="flex h-full w-full items-center justify-center bg-gradient-to-br from-muted to-secondary text-muted-foreground">
              <Package className="h-12 w-12 opacity-60" aria-hidden="true" />
            </div>
          )}
        </Link>

        <div className="absolute left-3 top-3 flex flex-wrap gap-1.5">
          {hasDiscount && discountPct > 0 ? (
            <Badge variant="destructive">-{discountPct}%</Badge>
          ) : null}
          {product.is_featured ? <Badge variant="default">Featured</Badge> : null}
        </div>

        <Button
          type="button"
          variant="secondary"
          size="icon"
          onClick={handleToggleWishlist}
          disabled={toggleWishlist.isPending}
          aria-label={
            isWishlisted
              ? `Remove ${product.name} from wishlist`
              : `Save ${product.name} to wishlist`
          }
          aria-pressed={isWishlisted}
          className="absolute right-3 top-3 h-8 w-8 rounded-full bg-card/90 shadow-xs backdrop-blur-xs hover:bg-card"
        >
          <Heart
            className={cn(
              "h-4 w-4 transition-colors",
              isWishlisted ? "fill-destructive text-destructive" : "text-muted-foreground",
            )}
          />
        </Button>
      </div>

      <div className="flex flex-1 flex-col justify-between gap-3 p-4">
        <div className="space-y-1.5">
          <div className="flex items-center justify-between gap-2 text-xs text-muted-foreground">
            <span className="truncate">{product.brand ?? "Storefront"}</span>
            <Badge variant={isAvailable ? "success" : "secondary"}>
              {isAvailable ? "Available" : "Unavailable"}
            </Badge>
          </div>

          <h3 className="line-clamp-2 text-sm font-semibold leading-snug text-foreground">
            <Link to={`/products/${product.id}`} className="hover:text-accent">
              {product.name}
            </Link>
          </h3>

          {product.review_count > 0 ? (
            <div
              className="flex items-center gap-1 text-xs text-muted-foreground"
              aria-label={`Rated ${averageRating.toFixed(1)} out of 5 from ${product.review_count} reviews`}
            >
              <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-400" aria-hidden="true" />
              <span className="font-medium text-foreground">{averageRating.toFixed(1)}</span>
              <span>({product.review_count})</span>
            </div>
          ) : null}
        </div>

        <div className="space-y-3 pt-1">
          <div className="flex items-baseline gap-2">
            <span className="text-base font-bold text-foreground">
              {formatPrice(displayPrice, product.currency)}
            </span>
            {hasDiscount ? (
              <span className="text-xs text-muted-foreground line-through">
                {formatPrice(basePrice, product.currency)}
              </span>
            ) : null}
          </div>

          <div className="flex items-center gap-2">
            <Button
              type="button"
              size="sm"
              className="flex-1"
              disabled={!isAvailable || addToCart.isPending}
              onClick={handleAddToCart}
            >
              <ShoppingCart className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Add to cart</span>
            </Button>
            <Button type="button" variant="outline" size="sm" asChild>
              <Link to={`/products/${product.id}`}>Details</Link>
            </Button>
          </div>
        </div>
      </div>
    </article>
  );
}
