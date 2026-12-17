import * as React from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  AlertCircle,
  ChevronLeft,
  ChevronRight,
  Plus,
  RefreshCw,
  Search,
  X,
} from "lucide-react";
import { toast } from "sonner";

import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useAuth } from "@/features/auth/hooks/use-auth";
import { useCategories } from "@/features/categories/hooks/use-categories";
import { ProductsTable } from "@/features/products/components/products-table";
import { useArchiveProduct } from "@/features/products/hooks/use-product-mutations";
import { useProducts } from "@/features/products/hooks/use-products";
import type {
  ProductResponse,
  ProductSortBy,
  ProductStatus,
  SortOrder,
} from "@/features/products/types/product.types";
import { extractApiError } from "@/lib/api-client";

const PAGE_SIZE = 20;

export function ProductsPage(): React.JSX.Element {
  const { user } = useAuth();
  const canManage = Boolean(user?.roles.includes("admin"));
  const [searchParams, setSearchParams] = useSearchParams();

  const initialSearch = searchParams.get("search") ?? "";
  const [searchInput, setSearchInput] = React.useState(initialSearch);
  const [pendingArchive, setPendingArchive] = React.useState<ProductResponse | null>(null);

  const page = Math.max(1, Number(searchParams.get("page") ?? "1") || 1);
  const categoryId = searchParams.get("category_id") || undefined;
  const statusParam = (searchParams.get("status") as ProductStatus | null) || undefined;
  const sortBy =
    (searchParams.get("sort_by") as ProductSortBy | null) || "created_at";
  const sortOrder = (searchParams.get("sort_order") as SortOrder | null) || "desc";
  const activeSearch = searchParams.get("search") || undefined;

  React.useEffect(() => {
    const timer = window.setTimeout(() => {
      const trimmed = searchInput.trim();
      const current = searchParams.get("search") ?? "";
      if (trimmed === current) return;
      const next = new URLSearchParams(searchParams);
      if (trimmed) {
        next.set("search", trimmed);
      } else {
        next.delete("search");
      }
      next.set("page", "1");
      setSearchParams(next, { replace: true });
    }, 300);

    return () => window.clearTimeout(timer);
  }, [searchInput, searchParams, setSearchParams]);

  const updateParam = (key: string, value: string | undefined): void => {
    const next = new URLSearchParams(searchParams);
    if (value) {
      next.set(key, value);
    } else {
      next.delete(key);
    }
    if (key !== "page") {
      next.set("page", "1");
    }
    setSearchParams(next, { replace: true });
  };

  const clearFilters = (): void => {
    setSearchInput("");
    setSearchParams({}, { replace: true });
  };

  const productsQuery = useProducts({
    page,
    page_size: PAGE_SIZE,
    search: activeSearch,
    category_id: categoryId,
    status: statusParam,
    sort_by: sortBy,
    sort_order: sortOrder,
  });
  const categoriesQuery = useCategories(true);
  const archiveMutation = useArchiveProduct();

  const hasActiveFilters = Boolean(
    activeSearch ||
      categoryId ||
      statusParam ||
      sortBy !== "created_at" ||
      sortOrder !== "desc",
  );

  const handleConfirmArchive = async (): Promise<void> => {
    if (!pendingArchive) return;
    try {
      const archived = await archiveMutation.mutateAsync(pendingArchive.id);
      toast.success(`Product "${archived.name}" archived.`);
      setPendingArchive(null);
    } catch (error) {
      toast.error(extractApiError(error).message);
    }
  };

  const totalPages = productsQuery.data?.total_pages ?? 1;

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 border-b border-border pb-6 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
            Products
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Manage catalog products, pricing, publishing status, and category assignments.
          </p>
        </div>

        {canManage ? (
          <Button asChild>
            <Link to="/products/new">
              <Plus className="h-4 w-4" aria-hidden="true" />
              <span>New Product</span>
            </Link>
          </Button>
        ) : null}
      </div>

      {/* Filters */}
      <div className="grid gap-3 rounded-xl border border-border bg-card p-4 sm:grid-cols-2 lg:grid-cols-5">
        <div className="relative sm:col-span-2 lg:col-span-2">
          <Search
            className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-muted-foreground"
            aria-hidden="true"
          />
          <Input
            value={searchInput}
            onChange={(event) => setSearchInput(event.target.value)}
            placeholder="Search by product name or SKU..."
            aria-label="Search products"
            className="pl-9 pr-9"
          />
          {searchInput ? (
            <button
              type="button"
              onClick={() => setSearchInput("")}
              aria-label="Clear search"
              className="absolute top-1/2 right-2.5 -translate-y-1/2 text-muted-foreground hover:text-foreground"
            >
              <X className="h-4 w-4" />
            </button>
          ) : null}
        </div>

        <select
          aria-label="Filter by category"
          value={categoryId ?? ""}
          onChange={(event) => updateParam("category_id", event.target.value || undefined)}
          className="flex h-10 w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground focus-visible:border-accent"
        >
          <option value="">All categories</option>
          {(categoriesQuery.data ?? []).map((cat) => (
            <option key={cat.id} value={cat.id}>
              {cat.name}
            </option>
          ))}
        </select>

        <select
          aria-label="Filter by status"
          value={statusParam ?? ""}
          onChange={(event) => updateParam("status", event.target.value || undefined)}
          className="flex h-10 w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground focus-visible:border-accent"
        >
          <option value="">All statuses</option>
          <option value="active">Active</option>
          <option value="draft">Draft</option>
          <option value="archived">Archived</option>
        </select>

        <select
          aria-label="Sort products"
          value={`${sortBy}:${sortOrder}`}
          onChange={(event) => {
            const [nextSortBy, nextOrder] = event.target.value.split(":");
            const next = new URLSearchParams(searchParams);
            next.set("sort_by", nextSortBy);
            next.set("sort_order", nextOrder);
            next.set("page", "1");
            setSearchParams(next, { replace: true });
          }}
          className="flex h-10 w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground focus-visible:border-accent"
        >
          <option value="created_at:desc">Newest first</option>
          <option value="created_at:asc">Oldest first</option>
          <option value="base_price:asc">Price: Low to High</option>
          <option value="base_price:desc">Price: High to Low</option>
          <option value="name:asc">Name: A to Z</option>
          <option value="name:desc">Name: Z to A</option>
        </select>

        {hasActiveFilters ? (
          <div className="flex items-center sm:col-span-2 lg:col-span-5">
            <Button type="button" variant="ghost" size="sm" onClick={clearFilters}>
              <X className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Clear filters</span>
            </Button>
          </div>
        ) : null}
      </div>

      {productsQuery.isError ? (
        <div className="flex flex-col items-start gap-3 rounded-xl border border-destructive/30 bg-red-50/60 p-6 text-sm text-destructive">
          <div className="flex items-center gap-2 font-medium">
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>Failed to load products.</span>
          </div>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => void productsQuery.refetch()}
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Retry</span>
          </Button>
        </div>
      ) : (
        <>
          <ProductsTable
            products={productsQuery.data?.items ?? []}
            categories={categoriesQuery.data ?? []}
            isLoading={productsQuery.isLoading}
            canManage={canManage}
            onArchiveRequest={setPendingArchive}
          />

          {productsQuery.data && productsQuery.data.total > 0 ? (
            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border pt-4 text-sm text-muted-foreground">
              <span>
                Page {productsQuery.data.page} of {Math.max(1, totalPages)} (
                {productsQuery.data.total} total)
              </span>

              <div className="flex items-center gap-2">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={page <= 1}
                  onClick={() => updateParam("page", String(page - 1))}
                >
                  <ChevronLeft className="h-4 w-4" aria-hidden="true" />
                  <span>Previous</span>
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={page >= totalPages}
                  onClick={() => updateParam("page", String(page + 1))}
                >
                  <span>Next</span>
                  <ChevronRight className="h-4 w-4" aria-hidden="true" />
                </Button>
              </div>
            </div>
          ) : null}
        </>
      )}

      <ConfirmDialog
        open={Boolean(pendingArchive)}
        onOpenChange={(open) => {
          if (!open) setPendingArchive(null);
        }}
        title="Archive product"
        description={
          pendingArchive
            ? `Are you sure you want to archive "${pendingArchive.name}" (SKU: ${pendingArchive.sku})? Archived products are hidden from customers.`
            : ""
        }
        confirmLabel="Archive Product"
        isPending={archiveMutation.isPending}
        onConfirm={handleConfirmArchive}
      />
    </div>
  );
}
