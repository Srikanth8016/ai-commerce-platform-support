import * as React from "react";
import { Link } from "react-router-dom";
import { ArrowRight, Layers } from "lucide-react";

import type { Category } from "@/features/categories/types/category.types";

interface CategoryCardProps {
  category: Category;
}

export function CategoryCard({ category }: CategoryCardProps): React.JSX.Element {
  return (
    <Link
      to={`/products?category_id=${encodeURIComponent(category.id)}`}
      className="group flex flex-col overflow-hidden rounded-xl border border-border bg-card transition-all hover:border-accent/50 hover:shadow-sm"
    >
      <div className="relative aspect-[16/10] w-full overflow-hidden bg-muted">
        {category.image_url ? (
          <img
            src={category.image_url}
            alt={category.name}
            loading="lazy"
            className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-105"
          />
        ) : (
          <div className="flex h-full w-full items-center justify-center bg-gradient-to-br from-muted to-secondary text-accent">
            <Layers className="h-10 w-10 opacity-80" aria-hidden="true" />
          </div>
        )}
      </div>

      <div className="flex flex-1 flex-col justify-between p-4">
        <div className="space-y-1">
          <h3 className="text-base font-semibold text-foreground group-hover:text-accent">
            {category.name}
          </h3>
          {category.description ? (
            <p className="line-clamp-2 text-xs text-muted-foreground">
              {category.description}
            </p>
          ) : null}
        </div>
        <span className="mt-3 inline-flex items-center gap-1 text-xs font-medium text-accent">
          Browse category
          <ArrowRight
            className="h-3.5 w-3.5 transition-transform group-hover:translate-x-0.5"
            aria-hidden="true"
          />
        </span>
      </div>
    </Link>
  );
}
