import * as React from "react";
import { Filter, X } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { Category } from "@/features/categories/types/category.types";

export interface ProductFilterValues {
  categoryId: string;
  brand: string;
  minPrice: string;
  maxPrice: string;
  featuredOnly: boolean;
}

interface ProductFiltersProps {
  categories: Category[];
  categoriesLoading?: boolean;
  values: ProductFilterValues;
  onApply: (next: ProductFilterValues) => void;
  onClear: () => void;
  hasActiveFilters: boolean;
}

export function ProductFilters({
  categories,
  categoriesLoading = false,
  values,
  onApply,
  onClear,
  hasActiveFilters,
}: ProductFiltersProps): React.JSX.Element {
  const [draft, setDraft] = React.useState<ProductFilterValues>(values);

  React.useEffect(() => {
    setDraft(values);
  }, [values]);

  const handleSubmit = (event: React.FormEvent<HTMLFormElement>): void => {
    event.preventDefault();
    onApply({
      ...draft,
      brand: draft.brand.trim(),
      minPrice: draft.minPrice.trim(),
      maxPrice: draft.maxPrice.trim(),
    });
  };

  return (
    <form
      onSubmit={handleSubmit}
      aria-label="Product filters"
      className="space-y-5 rounded-xl border border-border bg-card p-5"
    >
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Filter className="h-4 w-4 text-accent" aria-hidden="true" />
          <h2 className="text-sm font-semibold text-foreground">Filters</h2>
        </div>
        {hasActiveFilters ? (
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={onClear}
            className="h-auto px-2 py-1 text-xs text-muted-foreground hover:text-foreground"
          >
            <X className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Clear</span>
          </Button>
        ) : null}
      </div>

      <div className="space-y-1.5">
        <Label htmlFor="filter-category">Category</Label>
        <select
          id="filter-category"
          value={draft.categoryId}
          disabled={categoriesLoading}
          onChange={(e) => setDraft((prev) => ({ ...prev, categoryId: e.target.value }))}
          className="flex h-10 w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground focus-visible:border-accent disabled:opacity-50"
        >
          <option value="">All categories</option>
          {categories.map((category) => (
            <option key={category.id} value={category.id}>
              {category.name}
            </option>
          ))}
        </select>
      </div>

      <div className="space-y-1.5">
        <Label htmlFor="filter-brand">Brand</Label>
        <Input
          id="filter-brand"
          type="text"
          placeholder="e.g. AudioTech"
          value={draft.brand}
          onChange={(e) => setDraft((prev) => ({ ...prev, brand: e.target.value }))}
        />
      </div>

      <div className="grid grid-cols-2 gap-3">
        <div className="space-y-1.5">
          <Label htmlFor="filter-min-price">Min price</Label>
          <Input
            id="filter-min-price"
            type="number"
            min="0"
            step="0.01"
            placeholder="0"
            value={draft.minPrice}
            onChange={(e) => setDraft((prev) => ({ ...prev, minPrice: e.target.value }))}
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="filter-max-price">Max price</Label>
          <Input
            id="filter-max-price"
            type="number"
            min="0"
            step="0.01"
            placeholder="Any"
            value={draft.maxPrice}
            onChange={(e) => setDraft((prev) => ({ ...prev, maxPrice: e.target.value }))}
          />
        </div>
      </div>

      <label className="flex cursor-pointer items-center gap-2 text-sm text-foreground">
        <input
          type="checkbox"
          checked={draft.featuredOnly}
          onChange={(e) => setDraft((prev) => ({ ...prev, featuredOnly: e.target.checked }))}
          className="h-4 w-4 rounded border-input accent-accent"
        />
        <span>Featured products only</span>
      </label>

      <div className="flex gap-2 pt-1">
        <Button type="submit" size="sm" className="flex-1">
          Apply filters
        </Button>
        {hasActiveFilters ? (
          <Button type="button" variant="outline" size="sm" onClick={onClear}>
            Reset
          </Button>
        ) : null}
      </div>
    </form>
  );
}
