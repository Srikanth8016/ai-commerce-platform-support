import * as React from "react";
import { Link } from "react-router-dom";
import { ArrowRight, ShoppingBag, Sparkles } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/features/auth/hooks/use-auth";

export function HeroSection(): React.JSX.Element {
  const { isAuthenticated, user } = useAuth();

  return (
    <section
      aria-label="Storefront hero"
      className="relative overflow-hidden rounded-2xl border border-border bg-gradient-to-br from-card via-card to-muted/60 px-6 py-12 shadow-xs sm:px-10 lg:px-14 lg:py-16"
    >
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -right-24 -top-24 h-72 w-72 rounded-full bg-accent/10 blur-3xl"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -bottom-24 right-16 h-64 w-64 rounded-full bg-primary/5 blur-3xl"
      />

      <div className="relative grid items-center gap-8 lg:grid-cols-[1.2fr_0.8fr]">
        <div className="space-y-5">
          <Badge variant="secondary" className="gap-1.5">
            <Sparkles className="h-3.5 w-3.5 text-accent" aria-hidden="true" />
            <span>Curated Storefront</span>
          </Badge>

          <h1 className="text-3xl font-bold tracking-tight text-foreground sm:text-4xl lg:text-5xl">
            Everyday essentials &amp; modern gear, built for reliability.
          </h1>

          <p className="max-w-xl text-base text-muted-foreground sm:text-lg">
            {isAuthenticated && user
              ? `Welcome back, ${user.first_name}. Explore our latest catalog arrivals, verified customer ratings, and curated collections.`
              : "Discover quality products across every category with transparent pricing, verified buyer reviews, and seamless cart management."}
          </p>

          <div className="flex flex-wrap gap-3 pt-2">
            <Button asChild size="lg">
              <Link to="/products">
                <ShoppingBag className="h-4 w-4" aria-hidden="true" />
                <span>Shop Now</span>
              </Link>
            </Button>
            <Button asChild variant="outline" size="lg">
              <Link to="/products?is_featured=true">
                <span>Featured Collection</span>
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
            </Button>
          </div>
        </div>

        <div
          aria-hidden="true"
          className="hidden grid-cols-2 gap-4 lg:grid"
        >
          <div className="space-y-4">
            <div className="rounded-xl border border-border bg-card p-5 shadow-xs">
              <p className="text-xs font-medium uppercase tracking-wider text-accent">
                Verified Quality
              </p>
              <p className="mt-1 text-lg font-semibold text-foreground">
                Real Buyer Reviews
              </p>
              <p className="mt-1 text-xs text-muted-foreground">
                Moderated ratings &amp; verified purchase badges.
              </p>
            </div>
            <div className="rounded-xl border border-border bg-accent/10 p-5">
              <p className="text-xs font-medium uppercase tracking-wider text-accent">
                Live Catalog
              </p>
              <p className="mt-1 text-lg font-semibold text-foreground">
                Smart Filtering
              </p>
              <p className="mt-1 text-xs text-muted-foreground">
                Search by keyword, category, brand, or price range.
              </p>
            </div>
          </div>
          <div className="mt-6 space-y-4">
            <div className="rounded-xl border border-border bg-primary p-5 text-primary-foreground shadow-xs">
              <p className="text-xs font-medium uppercase tracking-wider opacity-80">
                Persistent Cart
              </p>
              <p className="mt-1 text-lg font-semibold">
                Guest &amp; Member Ready
              </p>
              <p className="mt-1 text-xs opacity-80">
                Save items to your cart or wishlist anytime.
              </p>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
