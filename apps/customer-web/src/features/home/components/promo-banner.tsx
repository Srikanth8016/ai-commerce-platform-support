import * as React from "react";
import { Link } from "react-router-dom";
import { ArrowRight, Tag } from "lucide-react";

import { Button } from "@/components/ui/button";

export function PromoBanner(): React.JSX.Element {
  return (
    <section
      aria-label="Promotional banner"
      className="flex flex-col items-start justify-between gap-6 rounded-2xl border border-border bg-primary px-6 py-8 text-primary-foreground sm:flex-row sm:items-center sm:px-10"
    >
      <div className="space-y-2">
        <div className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-primary-foreground/80">
          <Tag className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Catalog Highlights</span>
        </div>
        <h2 className="text-xl font-bold tracking-tight sm:text-2xl">
          Discover top-rated essentials across every department
        </h2>
        <p className="max-w-xl text-sm text-primary-foreground/80">
          Filter by category, compare prices, and read verified customer reviews before you buy.
        </p>
      </div>

      <Button variant="secondary" size="lg" asChild className="shrink-0">
        <Link to="/products">
          <span>Explore Catalog</span>
          <ArrowRight className="h-4 w-4" aria-hidden="true" />
        </Link>
      </Button>
    </section>
  );
}
