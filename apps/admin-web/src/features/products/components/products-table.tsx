import * as React from "react";
import { Link } from "react-router-dom";
import { Archive, Edit, Image as ImageIcon, Package, Star } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import type { CategoryResponse } from "@/features/categories/types/category.types";
import type { ProductResponse } from "@/features/products/types/product.types";
import { formatCurrency, formatDate } from "@/lib/utils";

interface ProductsTableProps {
  products: ProductResponse[];
  categories: CategoryResponse[];
  isLoading: boolean;
  canManage: boolean;
  onArchiveRequest: (product: ProductResponse) => void;
}

function getStatusVariant(
  status: string,
): "default" | "secondary" | "success" | "warning" | "destructive" {
  switch (status.toLowerCase()) {
    case "active":
      return "success";
    case "draft":
      return "warning";
    case "archived":
      return "secondary";
    default:
      return "secondary";
  }
}

function getPrimaryImageUrl(product: ProductResponse): string | null {
  const primary = product.images.find((img) => img.is_primary);
  return primary?.image_url ?? product.images[0]?.image_url ?? null;
}

export function ProductsTable({
  products,
  categories,
  isLoading,
  canManage,
  onArchiveRequest,
}: ProductsTableProps): React.JSX.Element {
  const categoryMap = React.useMemo(() => {
    return new Map(categories.map((cat) => [cat.id, cat.name]));
  }, [categories]);

  if (isLoading) {
    return (
      <div className="space-y-3" aria-label="Loading products">
        <Skeleton className="h-14 w-full" />
        <Skeleton className="h-14 w-full" />
        <Skeleton className="h-14 w-full" />
      </div>
    );
  }

  if (products.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-border bg-card py-12 text-center">
        <Package className="mb-3 h-10 w-10 text-muted-foreground/60" aria-hidden="true" />
        <p className="text-base font-semibold text-foreground">No products found</p>
        <p className="mt-1 text-sm text-muted-foreground">
          Adjust your search or filters, or create a new catalog product.
        </p>
      </div>
    );
  }

  return (
    <>
      {/* Mobile cards */}
      <div className="space-y-3 md:hidden">
        {products.map((product) => {
          const thumb = getPrimaryImageUrl(product);
          const categoryNames = product.category_ids
            .map((id) => categoryMap.get(id))
            .filter(Boolean)
            .join(", ");

          return (
            <div
              key={product.id}
              className="space-y-3 rounded-xl border border-border bg-card p-4 shadow-xs"
            >
              <div className="flex items-start gap-3">
                <div className="flex h-12 w-12 shrink-0 items-center justify-center overflow-hidden rounded-lg border border-border bg-muted">
                  {thumb ? (
                    <img
                      src={thumb}
                      alt={product.name}
                      className="h-full w-full object-cover"
                    />
                  ) : (
                    <ImageIcon className="h-5 w-5 text-muted-foreground" aria-hidden="true" />
                  )}
                </div>

                <div className="min-w-0 flex-1">
                  <div className="flex items-start justify-between gap-2">
                    <p className="truncate font-semibold text-foreground">{product.name}</p>
                    <Badge variant={getStatusVariant(product.status)}>{product.status}</Badge>
                  </div>
                  <p className="font-mono text-xs text-muted-foreground">SKU: {product.sku}</p>
                  {categoryNames ? (
                    <p className="truncate text-xs text-muted-foreground">{categoryNames}</p>
                  ) : null}
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
                <div className="font-semibold text-foreground">
                  {product.sale_price !== null ? (
                    <span className="inline-flex items-center gap-1.5">
                      <span>{formatCurrency(product.sale_price, product.currency)}</span>
                      <span className="text-xs font-normal text-muted-foreground line-through">
                        {formatCurrency(product.base_price, product.currency)}
                      </span>
                    </span>
                  ) : (
                    formatCurrency(product.base_price, product.currency)
                  )}
                </div>

                <div className="flex items-center gap-1 text-xs text-muted-foreground">
                  <Star className="h-3.5 w-3.5 text-amber-500" aria-hidden="true" />
                  <span>
                    {Number(product.average_rating).toFixed(1)} ({product.review_count})
                  </span>
                </div>
              </div>

              {canManage ? (
                <div className="flex items-center gap-2 border-t border-border pt-3">
                  <Button asChild variant="outline" size="sm" className="flex-1">
                    <Link to={`/products/${product.id}/edit`}>
                      <Edit className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>Edit</span>
                    </Link>
                  </Button>
                  {product.status !== "archived" ? (
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() => onArchiveRequest(product)}
                      aria-label={`Archive ${product.name}`}
                    >
                      <Archive className="h-3.5 w-3.5" aria-hidden="true" />
                    </Button>
                  ) : null}
                </div>
              ) : null}
            </div>
          );
        })}
      </div>

      {/* Desktop table */}
      <div className="hidden overflow-x-auto rounded-xl border border-border bg-card md:block">
        <table className="w-full border-collapse text-left text-sm">
          <thead>
            <tr className="border-b border-border bg-muted/40 text-xs font-medium text-muted-foreground">
              <th className="px-4 py-3">Product</th>
              <th className="px-4 py-3">SKU</th>
              <th className="px-4 py-3">Categories</th>
              <th className="px-4 py-3">Price</th>
              <th className="px-4 py-3">Rating</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Created</th>
              {canManage ? <th className="px-4 py-3 text-right">Actions</th> : null}
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {products.map((product) => {
              const thumb = getPrimaryImageUrl(product);
              const categoryNames = product.category_ids
                .map((id) => categoryMap.get(id))
                .filter(Boolean);

              return (
                <tr key={product.id} className="hover:bg-muted/30">
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-3">
                      <div className="flex h-10 w-10 shrink-0 items-center justify-center overflow-hidden rounded-lg border border-border bg-muted">
                        {thumb ? (
                          <img
                            src={thumb}
                            alt={product.name}
                            className="h-full w-full object-cover"
                          />
                        ) : (
                          <ImageIcon
                            className="h-4 w-4 text-muted-foreground"
                            aria-hidden="true"
                          />
                        )}
                      </div>
                      <div className="min-w-0">
                        <p className="truncate font-medium text-foreground">{product.name}</p>
                        {product.brand ? (
                          <p className="truncate text-xs text-muted-foreground">
                            {product.brand}
                          </p>
                        ) : null}
                      </div>
                    </div>
                  </td>
                  <td className="px-4 py-3 font-mono text-xs text-muted-foreground">
                    {product.sku}
                  </td>
                  <td className="px-4 py-3 text-xs text-muted-foreground">
                    {categoryNames.length > 0 ? categoryNames.join(", ") : "Uncategorized"}
                  </td>
                  <td className="px-4 py-3 font-medium text-foreground">
                    {product.sale_price !== null ? (
                      <div className="flex flex-col">
                        <span>{formatCurrency(product.sale_price, product.currency)}</span>
                        <span className="text-xs font-normal text-muted-foreground line-through">
                          {formatCurrency(product.base_price, product.currency)}
                        </span>
                      </div>
                    ) : (
                      formatCurrency(product.base_price, product.currency)
                    )}
                  </td>
                  <td className="px-4 py-3 text-xs text-muted-foreground">
                    <span className="inline-flex items-center gap-1">
                      <Star className="h-3.5 w-3.5 text-amber-500" aria-hidden="true" />
                      {Number(product.average_rating).toFixed(1)} ({product.review_count})
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <Badge variant={getStatusVariant(product.status)}>
                        {product.status}
                      </Badge>
                      {product.is_featured ? <Badge variant="default">Featured</Badge> : null}
                    </div>
                  </td>
                  <td className="px-4 py-3 text-xs text-muted-foreground">
                    {formatDate(product.created_at)}
                  </td>
                  {canManage ? (
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-2">
                        <Button asChild variant="outline" size="sm">
                          <Link to={`/products/${product.id}/edit`}>
                            <Edit className="h-3.5 w-3.5" aria-hidden="true" />
                            <span>Edit</span>
                          </Link>
                        </Button>
                        {product.status !== "archived" ? (
                          <Button
                            type="button"
                            variant="ghost"
                            size="sm"
                            className="text-muted-foreground hover:text-destructive"
                            onClick={() => onArchiveRequest(product)}
                            aria-label={`Archive ${product.name}`}
                          >
                            <Archive className="h-3.5 w-3.5" aria-hidden="true" />
                          </Button>
                        ) : null}
                      </div>
                    </td>
                  ) : null}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </>
  );
}
