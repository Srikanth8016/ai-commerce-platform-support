import * as React from "react";
import { Link, useSearchParams } from "react-router-dom";
import { AlertCircle, ChevronLeft, ChevronRight, RefreshCw, RotateCcw } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useMyRefunds } from "@/features/orders/hooks/use-order";
import { ReturnCard } from "@/features/returns/components/return-card";
import { useReturns } from "@/features/returns/hooks/use-returns";

const PAGE_SIZE = 10;

function parsePage(value: string | null): number {
  const parsed = Number.parseInt(value ?? "1", 10);
  return Number.isFinite(parsed) && parsed >= 1 ? parsed : 1;
}

export function ReturnsPage(): React.JSX.Element {
  const [searchParams, setSearchParams] = useSearchParams();
  const page = parsePage(searchParams.get("page"));
  const offset = (page - 1) * PAGE_SIZE;

  const { data, isLoading, isError, refetch } = useReturns({
    limit: PAGE_SIZE,
    offset,
  });
  const { data: refundsPage } = useMyRefunds(Boolean(data && data.items.length > 0));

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

  const total = data?.total ?? 0;
  const totalPages = total > 0 ? Math.ceil(total / PAGE_SIZE) : 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-border pb-5">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
            Returns &amp; Refunds
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Track your return requests and refund status updates.
          </p>
        </div>

        <Button variant="outline" size="sm" asChild>
          <Link to="/account/orders">View Orders</Link>
        </Button>
      </div>

      {isLoading ? (
        <div className="space-y-4" aria-label="Loading returns">
          <Skeleton className="h-28 w-full rounded-xl" />
          <Skeleton className="h-28 w-full rounded-xl" />
        </div>
      ) : isError ? (
        <div
          role="alert"
          className="flex flex-col items-center justify-center rounded-xl border border-border bg-card px-6 py-16 text-center"
        >
          <AlertCircle className="h-10 w-10 text-destructive" aria-hidden="true" />
          <h2 className="mt-4 text-lg font-semibold text-foreground">
            Unable to load return requests
          </h2>
          <p className="mt-1 max-w-md text-sm text-muted-foreground">
            There was a problem retrieving your returns. Please try again.
          </p>
          <Button type="button" variant="outline" className="mt-5" onClick={() => void refetch()}>
            <RefreshCw className="h-4 w-4" aria-hidden="true" />
            <span>Retry</span>
          </Button>
        </div>
      ) : !data || data.items.length === 0 ? (
        <div className="flex flex-col items-center justify-center rounded-xl border border-border bg-card px-6 py-16 text-center">
          <RotateCcw className="h-12 w-12 text-muted-foreground" aria-hidden="true" />
          <h2 className="mt-4 text-xl font-semibold text-foreground">
            No return requests yet
          </h2>
          <p className="mt-2 max-w-md text-sm text-muted-foreground">
            You can request a return from any eligible delivered order in your order history.
          </p>
          <Button asChild className="mt-6">
            <Link to="/account/orders">Go to Order History</Link>
          </Button>
        </div>
      ) : (
        <div className="space-y-4">
          {data.items.map((ret) => {
            const matchingRefund = (refundsPage?.items ?? []).find(
              (r) => r.return_request_id === ret.id,
            );
            return (
              <ReturnCard
                key={ret.id}
                returnRequest={ret}
                refund={matchingRefund}
              />
            );
          })}

          {totalPages > 1 ? (
            <nav
              aria-label="Returns pagination"
              className="flex flex-col items-center justify-between gap-3 border-t border-border pt-6 sm:flex-row"
            >
              <p className="text-sm text-muted-foreground">
                Page <span className="font-medium text-foreground">{page}</span> of{" "}
                <span className="font-medium text-foreground">{totalPages}</span> &middot;{" "}
                <span className="font-medium text-foreground">{total}</span>{" "}
                {total === 1 ? "return" : "returns"}
              </p>

              <div className="flex items-center gap-2">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={page <= 1}
                  onClick={() => handlePageChange(page - 1)}
                >
                  <ChevronLeft className="h-4 w-4" aria-hidden="true" />
                  <span>Previous</span>
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={page >= totalPages}
                  onClick={() => handlePageChange(page + 1)}
                >
                  <span>Next</span>
                  <ChevronRight className="h-4 w-4" aria-hidden="true" />
                </Button>
              </div>
            </nav>
          ) : null}
        </div>
      )}
    </div>
  );
}
