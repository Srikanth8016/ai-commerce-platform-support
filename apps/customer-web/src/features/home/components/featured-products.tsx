import * as React from "react";
import { Link } from "react-router-dom";
import { ArrowRight } from "lucide-react";

import { Button } from "@/components/ui/button";
import { ProductGrid } from "@/features/products/components/product-grid";
import { useFeaturedProducts } from "@/features/products/hooks/use-products";

export function FeaturedProducts(): React.JSX.Element {
  const { data, isLoading, isError, refetch } = useFeaturedProducts(8);

  return (
    <section aria-label="Featured products" className="space-y-6">
      <div className="flex items-end justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-foreground">
            Featured Products
          </h2>
          <p className="mt-1 text-sm text-muted-foreground">
            Highlighted picks from our active catalog.
          </p>
        </div>
        <Button variant="ghost" size="sm" asChild>
          <Link to="/products?is_featured=true">
            <span>View all featured</span>
            <ArrowRight className="h-4 w-4" aria-hidden="true" />
          </Link>
        </Button>
      </div>

      <ProductGrid
        products={data?.items ?? []}
        isLoading={isLoading}
        isError={isError}
        onRetry={() => void refetch()}
        emptyTitle="No featured products right now"
        emptyDescription="Browse the full catalog to explore all available products."
        skeletonCount={4}
      />
    </section>
  );
}
