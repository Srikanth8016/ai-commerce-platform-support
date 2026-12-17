import * as React from "react";
import { useSearchParams } from "react-router-dom";
import { Search, SlidersHorizontal, X } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useCategories } from "@/features/categories/hooks/use-categories";
import {
  ProductFilters,
  type ProductFilterValues,
} from "@/features/products/components/product-filters";
import { ProductGrid } from "@/features/products/components/product-grid";
import { ProductPagination } from "@/features/products/components/product-pagination";
import { ProductSort } from "@/features/products/components/product-sort";
import { useProducts } from "@/features/products/hooks/use-products";
import type {
  ProductQueryParams,
  ProductSortBy,
  SortOrder,
} from "@/features/products/types/product.types";

const PAGE_SIZE = 12;
const SEARCH_DEBOUNCE_MS = 350;

const VALID_SORT_BY: ReadonlySet<string> = new Set([
  "created_at",
  "base_price",
  "name",
  "updated_at",
]);
const VALID_SORT_ORDER: ReadonlySet<string> = new Set(["asc", "desc"]);

function parsePageParam(value: string | null): number {
  const parsed = Number.parseInt(value ?? "1", 10);
  return Number.isFinite(parsed) && parsed >= 1 ? parsed : 1;
}

export function ProductListPage(): React.JSX.Element {
  const [searchParams, setSearchParams] = useSearchParams();
  const [mobileFiltersOpen, setMobileFiltersOpen] = React.useState(false);

  const urlSearch = searchParams.get("search") ?? "";
  const urlCategoryId = searchParams.get("category_id") ?? "";
  const urlBrand = searchParams.get("brand") ?? "";
  const urlMinPrice = searchParams.get("min_price") ?? "";
  const urlMaxPrice = searchParams.get("max_price") ?? "";
  const urlFeatured = searchParams.get("is_featured") === "true";
  const urlPage = parsePageParam(searchParams.get("page"));

  const rawSortBy = searchParams.get("sort_by") ?? "created_at";
  const sortBy: ProductSortBy = VALID_SORT_BY.has(rawSortBy)
    ? (rawSortBy as ProductSortBy)
    : "created_at";

  const rawSortOrder = searchParams.get("sort_order") ?? "desc";
  const sortOrder: SortOrder = VALID_SORT_ORDER.has(rawSortOrder)
    ? (rawSortOrder as SortOrder)
    : "desc";

  const [searchInput, setSearchInput] = React.useState(urlSearch);

  React.useEffect(() => {
    setSearchInput(urlSearch);
  }, [urlSearch]);

  React.useEffect(() => {
    const trimmed = searchInput.trim();
    if (trimmed === urlSearch) {
      return;
    }

    const timer = window.setTimeout(() => {
      setSearchParams(
        (prev) => {
          const next = new URLSearchParams(prev);
          if (trimmed) {
            next.set("search", trimmed);
          } else {
            next.delete("search");
          }
          next.delete("page");
          return next;
        },
        { replace: true },
      );
    }, SEARCH_DEBOUNCE_MS);

    return () => {
      window.clearTimeout(timer);
    };
  }, [searchInput, urlSearch, setSearchParams]);

  const queryParams = React.useMemo<ProductQueryParams>(
    () => ({
      page: urlPage,
      page_size: PAGE_SIZE,
      search: urlSearch || undefined,
      category_id: urlCategoryId || undefined,
      brand: urlBrand || undefined,
      min_price: urlMinPrice || undefined,
      max_price: urlMaxPrice || undefined,
      is_featured: urlFeatured ? true : undefined,
      sort_by: sortBy,
      sort_order: sortOrder,
    }),
    [
      urlPage,
      urlSearch,
      urlCategoryId,
      urlBrand,
      urlMinPrice,
      urlMaxPrice,
      urlFeatured,
      sortBy,
      sortOrder,
    ],
  );

  const { data: categories = [], isLoading: categoriesLoading } = useCategories();
  const {
    data: productPage,
    isLoading,
    isError,
    refetch,
  } = useProducts(queryParams);

  const filterValues: ProductFilterValues = {
    categoryId: urlCategoryId,
    brand: urlBrand,
    minPrice: urlMinPrice,
    maxPrice: urlMaxPrice,
    featuredOnly: urlFeatured,
  };

  const hasActiveFilters = Boolean(
    urlSearch ||
      urlCategoryId ||
      urlBrand ||
      urlMinPrice ||
      urlMaxPrice ||
      urlFeatured,
  );

  const handleApplyFilters = (nextValues: ProductFilterValues): void => {
    setSearchParams((prev) => {
      const next = new URLSearchParams(prev);
      if (nextValues.categoryId) {
        next.set("category_id", nextValues.categoryId);
      } else {
        next.delete("category_id");
      }
      if (nextValues.brand) {
        next.set("brand", nextValues.brand);
      } else {
        next.delete("brand");
      }
      if (nextValues.minPrice) {
        next.set("min_price", nextValues.minPrice);
      } else {
        next.delete("min_price");
      }
      if (nextValues.maxPrice) {
        next.set("max_price", nextValues.maxPrice);
      } else {
        next.delete("max_price");
      }
      if (nextValues.featuredOnly) {
        next.set("is_featured", "true");
      } else {
        next.delete("is_featured");
      }
      next.delete("page");
      return next;
    });
    setMobileFiltersOpen(false);
  };

  const handleClearAll = (): void => {
    setSearchInput("");
    setSearchParams((prev) => {
      const next = new URLSearchParams();
      const currentSortBy = prev.get("sort_by");
      const currentSortOrder = prev.get("sort_order");
      if (currentSortBy) next.set("sort_by", currentSortBy);
      if (currentSortOrder) next.set("sort_order", currentSortOrder);
      return next;
    });
    setMobileFiltersOpen(false);
  };

  const handleClearSearch = (): void => {
    setSearchInput("");
    setSearchParams((prev) => {
      const next = new URLSearchParams(prev);
      next.delete("search");
      next.delete("page");
      return next;
    });
  };

  const handleSortChange = (nextSortBy: ProductSortBy, nextSortOrder: SortOrder): void => {
    setSearchParams((prev) => {
      const next = new URLSearchParams(prev);
      next.set("sort_by", nextSortBy);
      next.set("sort_order", nextSortOrder);
      next.delete("page");
      return next;
    });
  };

  const handlePageChange = (nextPage: number): void => {
    setSearchParams((prev) => {
      const next = new URLSearchParams(prev);
      if (nextPage <= 1) {
        next.delete("page");
      } else {
        next.set("page", String(nextPage));
      }
      return next;
    });
  };

  const selectedCategoryName = categories.find((c) => c.id === urlCategoryId)?.name;

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 border-b border-border pb-6 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
            Product Catalog
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            {productPage
              ? `${productPage.total} ${productPage.total === 1 ? "product" : "products"} available`
              : "Browse our curated selection of products."}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="relative w-full sm:w-72">
            <Search
              className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground"
              aria-hidden="true"
            />
            <Input
              type="search"
              aria-label="Search catalog"
              placeholder="Search products..."
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              className="pl-9 pr-9"
            />
            {searchInput ? (
              <button
                type="button"
                onClick={handleClearSearch}
                aria-label="Clear search"
                className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded p-0.5 text-muted-foreground hover:text-foreground"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            ) : null}
          </div>

          <Button
            type="button"
            variant="outline"
            size="sm"
            className="lg:hidden"
            onClick={() => setMobileFiltersOpen((prev) => !prev)}
            aria-expanded={mobileFiltersOpen}
            aria-controls="catalog-filters-panel"
          >
            <SlidersHorizontal className="h-4 w-4" aria-hidden="true" />
            <span>Filters</span>
          </Button>

          <ProductSort
            sortBy={sortBy}
            sortOrder={sortOrder}
            onChange={handleSortChange}
          />
        </div>
      </div>

      {hasActiveFilters ? (
        <div className="flex flex-wrap items-center gap-2" aria-label="Active filters">
          <span className="text-xs font-medium text-muted-foreground">Active:</span>
          {urlSearch ? <Badge variant="secondary">Search: {urlSearch}</Badge> : null}
          {urlCategoryId ? (
            <Badge variant="secondary">
              Category: {selectedCategoryName ?? urlCategoryId}
            </Badge>
          ) : null}
          {urlBrand ? <Badge variant="secondary">Brand: {urlBrand}</Badge> : null}
          {urlMinPrice ? <Badge variant="secondary">Min: ${urlMinPrice}</Badge> : null}
          {urlMaxPrice ? <Badge variant="secondary">Max: ${urlMaxPrice}</Badge> : null}
          {urlFeatured ? <Badge variant="secondary">Featured</Badge> : null}
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={handleClearAll}
            className="h-6 px-2 text-xs"
          >
            Clear all
          </Button>
        </div>
      ) : null}

      <div className="grid gap-8 lg:grid-cols-[260px_1fr]">
        <aside
          id="catalog-filters-panel"
          className={mobileFiltersOpen ? "block" : "hidden lg:block"}
        >
          <ProductFilters
            categories={categories}
            categoriesLoading={categoriesLoading}
            values={filterValues}
            onApply={handleApplyFilters}
            onClear={handleClearAll}
            hasActiveFilters={hasActiveFilters}
          />
        </aside>

        <div className="space-y-6">
          <ProductGrid
            products={productPage?.items ?? []}
            isLoading={isLoading}
            isError={isError}
            onRetry={() => void refetch()}
            onClearFilters={hasActiveFilters ? handleClearAll : undefined}
            emptyTitle="No matching products"
            emptyDescription={
              hasActiveFilters
                ? "No products match your current search or filter selection."
                : "No products are currently available in the catalog."
            }
          />

          {productPage ? (
            <ProductPagination
              page={productPage.page}
              totalPages={productPage.total_pages}
              totalItems={productPage.total}
              onPageChange={handlePageChange}
            />
          ) : null}
        </div>
      </div>
    </div>
  );
}
