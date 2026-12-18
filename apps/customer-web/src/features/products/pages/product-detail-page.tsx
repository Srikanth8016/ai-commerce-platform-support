import * as React from "react";
import { Link, useParams } from "react-router-dom";
import { isAxiosError } from "axios";
import {
  AlertCircle,
  ArrowLeft,
  Heart,
  Minus,
  Package,
  Plus,
  RefreshCw,
  ShoppingCart,
  Star,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/features/auth/hooks/use-auth";
import { useAddToCart } from "@/features/cart/hooks/use-cart";
import { useCategories } from "@/features/categories/hooks/use-categories";
import { ProductCard } from "@/features/products/components/product-card";
import { ProductPagination } from "@/features/products/components/product-pagination";
import {
  useProductDetail,
  useProductRatingSummary,
  useProductReviews,
} from "@/features/products/hooks/use-product-detail";
import { useProducts } from "@/features/products/hooks/use-products";
import { ReviewCard } from "@/features/reviews/components/review-card";
import { ReviewForm } from "@/features/reviews/components/review-form";
import { useToggleWishlist, useWishlist } from "@/features/wishlist/hooks/use-wishlist";
import { cn, formatPrice, parseDecimal } from "@/lib/utils";

export function ProductDetailPage(): React.JSX.Element {
  const { productId } = useParams<{ productId: string }>();
  const { isAuthenticated } = useAuth();
  const [selectedImageIndex, setSelectedImageIndex] = React.useState(0);
  const [selectedVariantId, setSelectedVariantId] = React.useState<string | null>(null);
  const [quantity, setQuantity] = React.useState(1);
  const [reviewPage, setReviewPage] = React.useState(1);
  const [showReviewForm, setShowReviewForm] = React.useState(false);

  const {
    data: product,
    isLoading,
    isError,
    error,
    refetch,
  } = useProductDetail(productId);

  const { data: categories = [] } = useCategories();
  const { data: ratingSummary } = useProductRatingSummary(product?.id);
  const { data: reviewsPage, isLoading: reviewsLoading } = useProductReviews(
    product?.id,
    reviewPage,
  );

  const primaryCategoryId = product?.category_ids[0];
  const { data: relatedProductsPage } = useProducts(
    {
      category_id: primaryCategoryId,
      page: 1,
      page_size: 5,
    },
    { enabled: Boolean(primaryCategoryId) },
  );

  const addToCart = useAddToCart();
  const { data: wishlist } = useWishlist();
  const toggleWishlist = useToggleWishlist();

  React.useEffect(() => {
    setSelectedImageIndex(0);
    setSelectedVariantId(null);
    setQuantity(1);
    setReviewPage(1);
  }, [productId]);

  if (isLoading) {
    return (
      <div className="space-y-8" aria-label="Loading product details">
        <Skeleton className="h-5 w-40" />
        <div className="grid gap-8 lg:grid-cols-2">
          <Skeleton className="aspect-square w-full rounded-xl" />
          <div className="space-y-4">
            <Skeleton className="h-8 w-3/4" />
            <Skeleton className="h-5 w-1/3" />
            <Skeleton className="h-10 w-1/2" />
            <Skeleton className="h-24 w-full" />
            <Skeleton className="h-11 w-full" />
          </div>
        </div>
      </div>
    );
  }

  const isNotFound =
    isAxiosError(error) && (error.response?.status === 404 || error.response?.status === 422);

  if (isNotFound || (!isError && !product)) {
    return (
      <div className="flex flex-col items-center justify-center rounded-xl border border-border bg-card px-6 py-16 text-center">
        <Package className="h-12 w-12 text-muted-foreground" aria-hidden="true" />
        <h1 className="mt-4 text-2xl font-bold text-foreground">Product not found</h1>
        <p className="mt-2 max-w-md text-sm text-muted-foreground">
          The product you are looking for does not exist or is no longer available.
        </p>
        <Button asChild className="mt-6">
          <Link to="/products">
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>Back to catalog</span>
          </Link>
        </Button>
      </div>
    );
  }

  if (isError || !product) {
    return (
      <div
        role="alert"
        className="flex flex-col items-center justify-center rounded-xl border border-border bg-card px-6 py-16 text-center"
      >
        <AlertCircle className="h-12 w-12 text-destructive" aria-hidden="true" />
        <h1 className="mt-4 text-xl font-bold text-foreground">Unable to load product</h1>
        <p className="mt-2 max-w-md text-sm text-muted-foreground">
          Something went wrong while retrieving product details.
        </p>
        <div className="mt-6 flex gap-3">
          <Button type="button" onClick={() => void refetch()}>
            <RefreshCw className="h-4 w-4" aria-hidden="true" />
            <span>Retry</span>
          </Button>
          <Button variant="outline" asChild>
            <Link to="/products">Back to catalog</Link>
          </Button>
        </div>
      </div>
    );
  }

  const activeVariants = product.variants.filter((variant) => variant.is_active);
  const selectedVariant =
    activeVariants.find((variant) => variant.id === selectedVariantId) ?? null;

  const images = [...product.images].sort((a, b) => a.display_order - b.display_order);
  const activeImage = images[selectedImageIndex] ?? images[0] ?? null;

  const basePrice = parseDecimal(product.base_price);
  const salePrice = product.sale_price !== null ? parseDecimal(product.sale_price) : null;
  const variantPrice =
    selectedVariant?.price_override !== null && selectedVariant?.price_override !== undefined
      ? parseDecimal(selectedVariant.price_override)
      : null;

  const hasDiscount =
    variantPrice === null && salePrice !== null && salePrice < basePrice && basePrice > 0;
  const displayPrice =
    variantPrice !== null ? variantPrice : hasDiscount ? salePrice : basePrice;
  const discountPct = hasDiscount
    ? Math.round(((basePrice - salePrice) / basePrice) * 100)
    : 0;

  const isAvailable = product.is_active && product.status === "active";
  const averageRating = parseDecimal(
    ratingSummary?.average_rating ?? product.average_rating,
  );
  const totalReviews = ratingSummary?.total_reviews ?? product.review_count;

  const productCategories = categories.filter((cat) =>
    product.category_ids.includes(cat.id),
  );

  const specEntries = Object.entries(product.metadata ?? {}).filter(
    ([, value]) => value !== null && value !== undefined && String(value).trim() !== "",
  );

  const savedWishlistItem = wishlist?.items.find(
    (item) =>
      item.product_id === product.id &&
      (selectedVariant ? item.variant_id === selectedVariant.id : item.variant_id === null),
  );
  const isWishlisted = Boolean(savedWishlistItem);

  const relatedProducts = (relatedProductsPage?.items ?? [])
    .filter((item) => item.id !== product.id)
    .slice(0, 4);

  const handleQuantityChange = (next: number): void => {
    if (!Number.isFinite(next)) return;
    setQuantity(Math.max(1, Math.floor(next)));
  };

  const handleAddToCart = (): void => {
    addToCart.mutate({
      product_id: product.id,
      variant_id: selectedVariant?.id ?? null,
      quantity,
    });
  };

  const handleToggleWishlist = (): void => {
    toggleWishlist.mutate({
      productId: product.id,
      variantId: selectedVariant?.id ?? null,
      existingItemId: savedWishlistItem?.id,
    });
  };

  const ratingBars = ratingSummary
    ? [
        { stars: 5, count: ratingSummary.five_star_count, pct: parseDecimal(ratingSummary.five_star_pct) },
        { stars: 4, count: ratingSummary.four_star_count, pct: parseDecimal(ratingSummary.four_star_pct) },
        { stars: 3, count: ratingSummary.three_star_count, pct: parseDecimal(ratingSummary.three_star_pct) },
        { stars: 2, count: ratingSummary.two_star_count, pct: parseDecimal(ratingSummary.two_star_pct) },
        { stars: 1, count: ratingSummary.one_star_count, pct: parseDecimal(ratingSummary.one_star_pct) },
      ]
    : [];

  return (
    <div className="space-y-12">
      <nav aria-label="Breadcrumb" className="flex items-center gap-2 text-sm text-muted-foreground">
        <Link to="/products" className="inline-flex items-center gap-1 hover:text-foreground">
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          <span>Catalog</span>
        </Link>
        {productCategories[0] ? (
          <>
            <span aria-hidden="true">/</span>
            <Link
              to={`/products?category_id=${encodeURIComponent(productCategories[0].id)}`}
              className="hover:text-foreground"
            >
              {productCategories[0].name}
            </Link>
          </>
        ) : null}
        <span aria-hidden="true">/</span>
        <span className="truncate text-foreground">{product.name}</span>
      </nav>

      <section className="grid gap-8 lg:grid-cols-2 lg:gap-12">
        <div className="space-y-4">
          <div className="relative aspect-square w-full overflow-hidden rounded-xl border border-border bg-muted">
            {activeImage ? (
              <img
                src={activeImage.image_url}
                alt={activeImage.alt_text || product.name}
                className="h-full w-full object-cover"
              />
            ) : (
              <div className="flex h-full w-full items-center justify-center bg-gradient-to-br from-muted to-secondary text-muted-foreground">
                <Package className="h-16 w-16 opacity-60" aria-hidden="true" />
              </div>
            )}
          </div>

          {images.length > 1 ? (
            <div className="flex gap-3 overflow-x-auto pb-1" role="list" aria-label="Product images">
              {images.map((image, index) => (
                <button
                  key={image.id}
                  type="button"
                  onClick={() => setSelectedImageIndex(index)}
                  aria-label={`View image ${index + 1}`}
                  aria-pressed={index === selectedImageIndex}
                  className={cn(
                    "relative h-20 w-20 shrink-0 overflow-hidden rounded-lg border bg-muted transition-all",
                    index === selectedImageIndex
                      ? "border-accent ring-2 ring-accent/30"
                      : "border-border opacity-75 hover:opacity-100",
                  )}
                >
                  <img
                    src={image.image_url}
                    alt={image.alt_text || `${product.name} thumbnail ${index + 1}`}
                    className="h-full w-full object-cover"
                  />
                </button>
              ))}
            </div>
          ) : null}
        </div>

        <div className="space-y-6">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              {product.brand ? <Badge variant="secondary">{product.brand}</Badge> : null}
              <Badge variant={isAvailable ? "success" : "secondary"}>
                {isAvailable ? "Available" : "Unavailable"}
              </Badge>
              {productCategories.map((cat) => (
                <Link
                  key={cat.id}
                  to={`/products?category_id=${encodeURIComponent(cat.id)}`}
                >
                  <Badge variant="secondary" className="hover:bg-muted/80">
                    {cat.name}
                  </Badge>
                </Link>
              ))}
            </div>

            <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
              {product.name}
            </h1>

            <p className="text-xs text-muted-foreground">
              SKU: <span className="font-mono text-foreground">{selectedVariant?.sku ?? product.sku}</span>
            </p>

            {totalReviews > 0 ? (
              <div className="flex items-center gap-2 pt-1 text-sm">
                <div className="flex items-center gap-1">
                  <Star className="h-4 w-4 fill-amber-400 text-amber-400" aria-hidden="true" />
                  <span className="font-semibold text-foreground">
                    {averageRating.toFixed(1)}
                  </span>
                </div>
                <span className="text-muted-foreground">
                  ({totalReviews} {totalReviews === 1 ? "review" : "reviews"})
                </span>
              </div>
            ) : (
              <p className="text-xs text-muted-foreground">No customer reviews yet</p>
            )}
          </div>

          <div className="flex flex-wrap items-baseline gap-3 border-y border-border py-4">
            <span className="text-3xl font-bold text-foreground">
              {formatPrice(displayPrice, product.currency)}
            </span>
            {hasDiscount ? (
              <>
                <span className="text-base text-muted-foreground line-through">
                  {formatPrice(basePrice, product.currency)}
                </span>
                <Badge variant="destructive">Save {discountPct}%</Badge>
              </>
            ) : null}
          </div>

          {product.short_description ? (
            <p className="text-sm leading-relaxed text-muted-foreground">
              {product.short_description}
            </p>
          ) : null}

          {activeVariants.length > 0 ? (
            <div className="space-y-2">
              <p className="text-sm font-medium text-foreground">Select option</p>
              <div className="flex flex-wrap gap-2">
                {activeVariants.map((variant) => {
                  const isSelected = selectedVariant?.id === variant.id;
                  return (
                    <Button
                      key={variant.id}
                      type="button"
                      variant={isSelected ? "default" : "outline"}
                      size="sm"
                      aria-pressed={isSelected}
                      onClick={() =>
                        setSelectedVariantId((prev) =>
                          prev === variant.id ? null : variant.id,
                        )
                      }
                    >
                      {variant.name}
                    </Button>
                  );
                })}
              </div>
            </div>
          ) : null}

          <div className="flex flex-wrap items-center gap-3 pt-2">
            <div className="flex items-center rounded-md border border-input bg-card">
              <button
                type="button"
                aria-label="Decrease quantity"
                disabled={quantity <= 1}
                onClick={() => handleQuantityChange(quantity - 1)}
                className="flex h-10 w-10 items-center justify-center text-foreground hover:bg-muted disabled:opacity-40"
              >
                <Minus className="h-4 w-4" aria-hidden="true" />
              </button>
              <input
                type="number"
                min={1}
                aria-label="Quantity"
                value={quantity}
                onChange={(e) => handleQuantityChange(Number(e.target.value))}
                className="h-10 w-14 border-x border-input bg-transparent text-center text-sm font-medium text-foreground focus:outline-none"
              />
              <button
                type="button"
                aria-label="Increase quantity"
                onClick={() => handleQuantityChange(quantity + 1)}
                className="flex h-10 w-10 items-center justify-center text-foreground hover:bg-muted"
              >
                <Plus className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>

            <Button
              type="button"
              size="lg"
              className="flex-1"
              disabled={!isAvailable || addToCart.isPending}
              onClick={handleAddToCart}
            >
              <ShoppingCart className="h-4 w-4" aria-hidden="true" />
              <span>{addToCart.isPending ? "Adding..." : "Add to cart"}</span>
            </Button>

            <Button
              type="button"
              variant="outline"
              size="lg"
              onClick={handleToggleWishlist}
              disabled={toggleWishlist.isPending}
              aria-label={isWishlisted ? "Remove from wishlist" : "Save to wishlist"}
              aria-pressed={isWishlisted}
            >
              <Heart
                className={cn(
                  "h-4 w-4",
                  isWishlisted ? "fill-destructive text-destructive" : "text-muted-foreground",
                )}
              />
              <span>{isWishlisted ? "Saved" : "Wishlist"}</span>
            </Button>

            <Button variant="ghost" size="sm" asChild>
              <Link to={`/assistant?productId=${encodeURIComponent(product.id)}`}>
                Ask AI about this product
              </Link>
            </Button>
          </div>

          {product.description ? (
            <div className="space-y-2 pt-2">
              <h2 className="text-base font-semibold text-foreground">Description</h2>
              <p className="whitespace-pre-line text-sm leading-relaxed text-muted-foreground">
                {product.description}
              </p>
            </div>
          ) : null}

          {specEntries.length > 0 ? (
            <Card>
              <CardHeader className="pb-3">
                <CardTitle className="text-base">Specifications</CardTitle>
              </CardHeader>
              <CardContent>
                <dl className="divide-y divide-border text-sm">
                  {specEntries.map(([key, value]) => (
                    <div key={key} className="flex justify-between gap-4 py-2">
                      <dt className="font-medium capitalize text-muted-foreground">
                        {key.replace(/_/g, " ")}
                      </dt>
                      <dd className="text-right text-foreground">
                        {typeof value === "object" ? JSON.stringify(value) : String(value)}
                      </dd>
                    </div>
                  ))}
                </dl>
              </CardContent>
            </Card>
          ) : null}
        </div>
      </section>

      <section aria-label="Customer reviews" className="space-y-6 border-t border-border pt-10">
        <h2 className="text-xl font-bold tracking-tight text-foreground">Customer Reviews</h2>

        <div className="grid gap-8 lg:grid-cols-[300px_1fr]">
          <Card className="h-fit">
            <CardHeader>
              <CardTitle className="text-base">Rating Summary</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex items-baseline gap-2">
                <span className="text-4xl font-bold text-foreground">
                  {averageRating.toFixed(1)}
                </span>
                <span className="text-sm text-muted-foreground">out of 5</span>
              </div>
              <p className="text-xs text-muted-foreground">
                Based on {totalReviews} {totalReviews === 1 ? "review" : "reviews"}
              </p>

              {ratingBars.length > 0 ? (
                <div className="space-y-2 pt-2">
                  {ratingBars.map((bar) => (
                    <div key={bar.stars} className="flex items-center gap-2 text-xs">
                      <span className="w-10 text-muted-foreground">{bar.stars} star</span>
                      <div className="h-2 flex-1 overflow-hidden rounded-full bg-muted">
                        <div
                          className="h-full rounded-full bg-amber-400"
                          style={{ width: `${Math.min(100, Math.max(0, bar.pct))}%` }}
                        />
                      </div>
                      <span className="w-8 text-right text-muted-foreground">{bar.count}</span>
                    </div>
                  ))}
                </div>
              ) : null}
            </CardContent>
          </Card>

          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-base font-semibold text-foreground">
                Verified &amp; Approved Reviews
              </h3>
              {isAuthenticated ? (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => setShowReviewForm((prev) => !prev)}
                >
                  {showReviewForm ? "Close review form" : "Write a review"}
                </Button>
              ) : (
                <Button variant="outline" size="sm" asChild>
                  <Link to="/login">Sign in to write a review</Link>
                </Button>
              )}
            </div>

            {showReviewForm && isAuthenticated ? (
              <ReviewForm productId={product.id} />
            ) : null}

            {reviewsLoading ? (
              <div className="space-y-4">
                <Skeleton className="h-28 w-full rounded-xl" />
                <Skeleton className="h-28 w-full rounded-xl" />
              </div>
            ) : reviewsPage && reviewsPage.items.length > 0 ? (
              <>
                {reviewsPage.items.map((review) => (
                  <ReviewCard key={review.id} review={review} productId={product.id} />
                ))}

                <ProductPagination
                  page={reviewsPage.page}
                  totalPages={reviewsPage.total_pages}
                  totalItems={reviewsPage.total}
                  onPageChange={setReviewPage}
                />
              </>
            ) : (
              <div className="rounded-xl border border-border bg-card p-8 text-center">
                <p className="text-sm text-muted-foreground">
                  There are no approved reviews for this product yet.
                </p>
              </div>
            )}
          </div>
        </div>
      </section>

      {relatedProducts.length > 0 ? (
        <section aria-label="Related products" className="space-y-6 border-t border-border pt-10">
          <div className="flex items-center justify-between">
            <h2 className="text-xl font-bold tracking-tight text-foreground">Related Products</h2>
            <Button variant="ghost" size="sm" asChild>
              <Link to={`/products?category_id=${encodeURIComponent(primaryCategoryId ?? "")}`}>
                View all in category
              </Link>
            </Button>
          </div>
          <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {relatedProducts.map((related) => (
              <ProductCard key={related.id} product={related} />
            ))}
          </div>
        </section>
      ) : null}
    </div>
  );
}
