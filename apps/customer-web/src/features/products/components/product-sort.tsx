import * as React from "react";

import type { ProductSortBy, SortOrder } from "@/features/products/types/product.types";

export interface SortOption {
  value: string;
  label: string;
  sortBy: ProductSortBy;
  sortOrder: SortOrder;
}

export const PRODUCT_SORT_OPTIONS: SortOption[] = [
  {
    value: "created_at:desc",
    label: "Newest",
    sortBy: "created_at",
    sortOrder: "desc",
  },
  {
    value: "base_price:asc",
    label: "Price: Low to High",
    sortBy: "base_price",
    sortOrder: "asc",
  },
  {
    value: "base_price:desc",
    label: "Price: High to Low",
    sortBy: "base_price",
    sortOrder: "desc",
  },
  {
    value: "name:asc",
    label: "Name: A to Z",
    sortBy: "name",
    sortOrder: "asc",
  },
  {
    value: "name:desc",
    label: "Name: Z to A",
    sortBy: "name",
    sortOrder: "desc",
  },
];

interface ProductSortProps {
  sortBy: ProductSortBy;
  sortOrder: SortOrder;
  onChange: (sortBy: ProductSortBy, sortOrder: SortOrder) => void;
}

export function ProductSort({
  sortBy,
  sortOrder,
  onChange,
}: ProductSortProps): React.JSX.Element {
  const currentValue = `${sortBy}:${sortOrder}`;

  const handleChange = (event: React.ChangeEvent<HTMLSelectElement>): void => {
    const selected = PRODUCT_SORT_OPTIONS.find(
      (opt) => opt.value === event.target.value,
    );
    if (selected) {
      onChange(selected.sortBy, selected.sortOrder);
    }
  };

  return (
    <div className="flex items-center gap-2">
      <label
        htmlFor="product-sort-select"
        className="text-xs font-medium whitespace-nowrap text-muted-foreground"
      >
        Sort by
      </label>
      <select
        id="product-sort-select"
        aria-label="Sort products"
        value={currentValue}
        onChange={handleChange}
        className="h-9 rounded-md border border-input bg-card px-3 text-sm text-foreground focus-visible:border-accent"
      >
        {PRODUCT_SORT_OPTIONS.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </div>
  );
}
