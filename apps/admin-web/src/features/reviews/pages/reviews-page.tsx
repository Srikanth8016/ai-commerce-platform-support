import * as React from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  AlertCircle,
  ChevronLeft,
  ChevronRight,
  Flag,
  RefreshCw,
  Search,
  X,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ReviewsTable } from "@/features/reviews/components/reviews-table";
import { useAdminReviews } from "@/features/reviews/hooks/use-reviews";
import type { ModerationStatus } from "@/features/reviews/types/review.types";

const PAGE_SIZE = 20;

export function ReviewsPage(): React.JSX.Element {
  const [searchParams, setSearchParams] = useSearchParams();
  const [productIdInput, setProductIdInput] = React.useState(
    searchParams.get("product_id") ?? "",
  );

  const page = Math.max(1, Number(searchParams.get("page") ?? "1") || 1);
  const statusParam =
    (searchParams.get("moderation_status") as ModerationStatus | null) || undefined;
  const productIdParam = searchParams.get("product_id") || undefined;

  const applySearch = (event: React.FormEvent): void => {
    event.preventDefault();
    const next = new URLSearchParams(searchParams);
    const cleaned = productIdInput.trim();
    if (cleaned) next.set("product_id", cleaned);
    else next.delete("product_id");
    next.set("page", "1");
    setSearchParams(next, { replace: true });
  };

  const updateParam = (key: string, value: string | undefined): void => {
    const next = new URLSearchParams(searchParams);
    if (value) next.set(key, value);
    else next.delete(key);
    if (key !== "page") next.set("page", "1");
    setSearchParams(next, { replace: true });
  };

  const clearFilters = (): void => {
    setProductIdInput("");
    setSearchParams({}, { replace: true });
  };

  const reviewsQuery = useAdminReviews({
    page,
    page_size: PAGE_SIZE,
    moderation_status: statusParam,
    product_id: productIdParam,
  });

  const hasActiveFilters = Boolean(statusParam || productIdParam);
  const totalPages = reviewsQuery.data?.total_pages ?? 1;

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 border-b border-border pb-6 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
            Product Reviews Moderation
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Approve, reject, hide, or restore customer product reviews.
          </p>
        </div>

        <Button asChild variant="outline">
          <Link to="/reviews/reported">
            <Flag className="h-4 w-4 text-destructive" aria-hidden="true" />
            <span>Reported Reviews</span>
          </Link>
        </Button>
      </div>

      <form
        onSubmit={applySearch}
        className="grid gap-3 rounded-xl border border-border bg-card p-4 sm:grid-cols-2 lg:grid-cols-3"
      >
        <div className="relative">
          <Search
            className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-muted-foreground"
            aria-hidden="true"
          />
          <Input
            value={productIdInput}
            onChange={(e) => setProductIdInput(e.target.value)}
            placeholder="Filter by Product UUID..."
            aria-label="Filter by Product UUID"
            className="pl-9"
          />
        </div>

        <select
          aria-label="Filter by moderation status"
          value={statusParam ?? ""}
          onChange={(e) =>
            updateParam("moderation_status", e.target.value || undefined)
          }
          className="flex h-10 w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground"
        >
          <option value="">All moderation statuses</option>
          <option value="pending">Pending</option>
          <option value="approved">Approved</option>
          <option value="rejected">Rejected</option>
          <option value="hidden">Hidden</option>
        </select>

        <div className="flex items-center gap-2">
          <Button type="submit" variant="outline" size="sm">
            Apply
          </Button>
          {hasActiveFilters ? (
            <Button type="button" variant="ghost" size="sm" onClick={clearFilters}>
              <X className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Clear</span>
            </Button>
          ) : null}
        </div>
      </form>

      {reviewsQuery.isError ? (
        <div className="flex flex-col items-start gap-3 rounded-xl border border-destructive/30 bg-red-50/60 p-6 text-sm text-destructive">
          <div className="flex items-center gap-2 font-medium">
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>Failed to load reviews.</span>
          </div>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => void reviewsQuery.refetch()}
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Retry</span>
          </Button>
        </div>
      ) : (
        <>
          <ReviewsTable
            reviews={reviewsQuery.data?.items ?? []}
            isLoading={reviewsQuery.isLoading}
          />

          {reviewsQuery.data && reviewsQuery.data.total > 0 ? (
            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border pt-4 text-sm text-muted-foreground">
              <span>
                Page {reviewsQuery.data.page} of {Math.max(1, totalPages)} (
                {reviewsQuery.data.total} total)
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
    </div>
  );
}
