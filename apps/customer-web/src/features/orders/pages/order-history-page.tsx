import * as React from "react";
import { Link, useSearchParams } from "react-router-dom";
import { AlertCircle, ChevronLeft, ChevronRight, Package, RefreshCw } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { OrderCard } from "@/features/orders/components/order-card";
import { useOrders } from "@/features/orders/hooks/use-orders";
import type { OrderStatus } from "@/features/orders/types/order.types";

const PAGE_SIZE = 10;

const ORDER_STATUS_OPTIONS: Array<{ value: OrderStatus | ""; label: string }> = [
  { value: "", label: "All statuses" },
  { value: "pending", label: "Pending" },
  { value: "confirmed", label: "Confirmed" },
  { value: "processing", label: "Processing" },
  { value: "shipped", label: "Shipped" },
  { value: "delivered", label: "Delivered" },
  { value: "cancelled", label: "Cancelled" },
];

const VALID_STATUSES: ReadonlySet<string> = new Set([
  "pending",
  "confirmed",
  "processing",
  "shipped",
  "delivered",
  "cancelled",
]);

function parsePage(value: string | null): number {
  const parsed = Number.parseInt(value ?? "1", 10);
  return Number.isFinite(parsed) && parsed >= 1 ? parsed : 1;
}

export function OrderHistoryPage(): React.JSX.Element {
  const [searchParams, setSearchParams] = useSearchParams();

  const rawStatus = searchParams.get("status") ?? "";
  const selectedStatus: OrderStatus | undefined = VALID_STATUSES.has(rawStatus)
    ? (rawStatus as OrderStatus)
    : undefined;
  const page = parsePage(searchParams.get("page"));
  const offset = (page - 1) * PAGE_SIZE;

  const { data, isLoading, isError, refetch } = useOrders({
    status: selectedStatus,
    limit: PAGE_SIZE,
    offset,
  });

  const handleStatusChange = (nextStatus: string): void => {
    setSearchParams((prev) => {
      const next = new URLSearchParams(prev);
      if (nextStatus) {
        next.set("status", nextStatus);
      } else {
        next.delete("status");
      }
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

  const total = data?.total ?? 0;
  const totalPages = total > 0 ? Math.ceil(total / PAGE_SIZE) : 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 border-b border-border pb-5 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
            Order History
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Track shipments, review past purchases, and manage active orders.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <label
            htmlFor="order-status-filter"
            className="text-xs font-medium text-muted-foreground"
          >
            Status
          </label>
          <select
            id="order-status-filter"
            aria-label="Filter by order status"
            value={selectedStatus ?? ""}
            onChange={(e) => handleStatusChange(e.target.value)}
            className="h-9 rounded-md border border-input bg-card px-3 text-sm text-foreground focus-visible:border-accent"
          >
            {ORDER_STATUS_OPTIONS.map((option) => (
              <option key={option.value || "all"} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      {isLoading ? (
        <div className="space-y-4" aria-label="Loading order history">
          <Skeleton className="h-28 w-full rounded-xl" />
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
            Unable to load your orders
          </h2>
          <p className="mt-1 max-w-md text-sm text-muted-foreground">
            There was a problem retrieving your order history. Please try again.
          </p>
          <Button type="button" variant="outline" className="mt-5" onClick={() => void refetch()}>
            <RefreshCw className="h-4 w-4" aria-hidden="true" />
            <span>Retry</span>
          </Button>
        </div>
      ) : !data || data.items.length === 0 ? (
        <div className="flex flex-col items-center justify-center rounded-xl border border-border bg-card px-6 py-16 text-center">
          <Package className="h-12 w-12 text-muted-foreground" aria-hidden="true" />
          <h2 className="mt-4 text-xl font-semibold text-foreground">
            {selectedStatus ? "No matching orders" : "You have no orders yet"}
          </h2>
          <p className="mt-2 max-w-md text-sm text-muted-foreground">
            {selectedStatus
              ? "No orders match the selected status filter."
              : "Once you place an order, it will appear here with tracking and status details."}
          </p>
          <div className="mt-6 flex gap-3">
            {selectedStatus ? (
              <Button variant="outline" onClick={() => handleStatusChange("")}>
                Clear filter
              </Button>
            ) : null}
            <Button asChild>
              <Link to="/products">Browse Catalog</Link>
            </Button>
          </div>
        </div>
      ) : (
        <div className="space-y-4">
          {data.items.map((order) => (
            <OrderCard key={order.id} order={order} />
          ))}

          {totalPages > 1 ? (
            <nav
              aria-label="Order history pagination"
              className="flex flex-col items-center justify-between gap-3 border-t border-border pt-6 sm:flex-row"
            >
              <p className="text-sm text-muted-foreground">
                Page <span className="font-medium text-foreground">{page}</span> of{" "}
                <span className="font-medium text-foreground">{totalPages}</span> &middot;{" "}
                <span className="font-medium text-foreground">{total}</span>{" "}
                {total === 1 ? "order" : "orders"}
              </p>

              <div className="flex items-center gap-2">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={page <= 1}
                  onClick={() => handlePageChange(page - 1)}
                  aria-label="Previous orders page"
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
                  aria-label="Next orders page"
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
