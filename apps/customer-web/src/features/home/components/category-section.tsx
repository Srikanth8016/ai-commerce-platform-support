import * as React from "react";
import { Link } from "react-router-dom";
import { AlertCircle, ArrowRight, Layers, RefreshCw } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { CategoryCard } from "@/features/categories/components/category-card";
import { useCategories } from "@/features/categories/hooks/use-categories";

export function CategorySection(): React.JSX.Element {
  const { data: categories = [], isLoading, isError, refetch } = useCategories();

  const topCategories = [...categories]
    .sort((a, b) => a.display_order - b.display_order)
    .slice(0, 8);

  return (
    <section aria-label="Shop by category" className="space-y-6">
      <div className="flex items-end justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-foreground">
            Shop by Category
          </h2>
          <p className="mt-1 text-sm text-muted-foreground">
            Explore products organized by department.
          </p>
        </div>
        <Button variant="ghost" size="sm" asChild>
          <Link to="/products">
            <span>All products</span>
            <ArrowRight className="h-4 w-4" aria-hidden="true" />
          </Link>
        </Button>
      </div>

      {isLoading ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4" aria-label="Loading categories">
          {Array.from({ length: 4 }).map((_, idx) => (
            <div key={idx} className="overflow-hidden rounded-xl border border-border bg-card">
              <Skeleton className="aspect-[16/10] w-full rounded-none" />
              <div className="space-y-2 p-4">
                <Skeleton className="h-5 w-1/2" />
                <Skeleton className="h-4 w-4/5" />
              </div>
            </div>
          ))}
        </div>
      ) : isError ? (
        <div
          role="alert"
          className="flex flex-col items-center justify-center rounded-xl border border-border bg-card px-6 py-10 text-center"
        >
          <AlertCircle className="h-8 w-8 text-destructive" aria-hidden="true" />
          <p className="mt-2 text-sm font-medium text-foreground">
            Unable to load categories
          </p>
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="mt-3"
            onClick={() => void refetch()}
          >
            <RefreshCw className="h-4 w-4" aria-hidden="true" />
            <span>Retry</span>
          </Button>
        </div>
      ) : topCategories.length === 0 ? (
        <div className="flex flex-col items-center justify-center rounded-xl border border-border bg-card px-6 py-10 text-center">
          <Layers className="h-8 w-8 text-muted-foreground" aria-hidden="true" />
          <p className="mt-2 text-sm font-medium text-foreground">No categories available</p>
          <p className="mt-1 text-xs text-muted-foreground">
            Categories will appear here once added to the catalog.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {topCategories.map((category) => (
            <CategoryCard key={category.id} category={category} />
          ))}
        </div>
      )}
    </section>
  );
}
