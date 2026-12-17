import * as React from "react";
import { useSearchParams } from "react-router-dom";
import {
  AlertCircle,
  ChevronLeft,
  ChevronRight,
  RefreshCw,
  Search,
  X,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { OrdersTable } from "@/features/orders/components/orders-table";
import { useAdminOrders } from "@/features/orders/hooks/use-orders";
import type {
  FulfillmentStatus,
  OrderStatus,
  PaymentStatus,
} from "@/features/orders/types/order.types";

const PAGE_SIZE = 20;

export function OrdersPage(): React.JSX.Element {
  const [searchParams, setSearchParams] = useSearchParams();
  const [orderNumberInput, setOrderNumberInput] = React.useState(
    searchParams.get("order_number") ?? "",
  );

  const page = Math.max(1, Number(searchParams.get("page") ?? "1") || 1);
  const offset = (page - 1) * PAGE_SIZE;

  const statusParam = (searchParams.get("status") as OrderStatus | null) || undefined;
  const paymentParam =
    (searchParams.get("payment_status") as PaymentStatus | null) || undefined;
  const fulfillmentParam =
    (searchParams.get("fulfillment_status") as FulfillmentStatus | null) || undefined;
  const orderNumberParam = searchParams.get("order_number") || undefined;

  React.useEffect(() => {
    const timer = window.setTimeout(() => {
      const cleaned = orderNumberInput.trim();
      const current = searchParams.get("order_number") ?? "";
      if (cleaned === current) return;
      const next = new URLSearchParams(searchParams);
      if (cleaned) {
        next.set("order_number", cleaned);
      } else {
        next.delete("order_number");
      }
      next.set("page", "1");
      setSearchParams(next, { replace: true });
    }, 300);

    return () => window.clearTimeout(timer);
  }, [orderNumberInput, searchParams, setSearchParams]);

  const updateParam = (key: string, value: string | undefined): void => {
    const next = new URLSearchParams(searchParams);
    if (value) {
      next.set(key, value);
    } else {
      next.delete(key);
    }
    if (key !== "page") {
      next.set("page", "1");
    }
    setSearchParams(next, { replace: true });
  };

  const clearFilters = (): void => {
    setOrderNumberInput("");
    setSearchParams({}, { replace: true });
  };

  const ordersQuery = useAdminOrders({
    limit: PAGE_SIZE,
    offset,
    status: statusParam,
    payment_status: paymentParam,
    fulfillment_status: fulfillmentParam,
    order_number: orderNumberParam,
  });

  const hasActiveFilters = Boolean(
    orderNumberParam || statusParam || paymentParam || fulfillmentParam,
  );
  const total = ordersQuery.data?.total ?? 0;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <div className="space-y-6">
      <div className="border-b border-border pb-6">
        <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
          Orders
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Monitor customer orders, payment states, lifecycle transitions, and shipments.
        </p>
      </div>

      <div className="grid gap-3 rounded-xl border border-border bg-card p-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="relative">
          <Search
            className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-muted-foreground"
            aria-hidden="true"
          />
          <Input
            value={orderNumberInput}
            onChange={(e) => setOrderNumberInput(e.target.value)}
            placeholder="Search order number..."
            aria-label="Search by order number"
            className="pl-9 pr-9"
          />
          {orderNumberInput ? (
            <button
              type="button"
              onClick={() => setOrderNumberInput("")}
              aria-label="Clear order search"
              className="absolute top-1/2 right-2.5 -translate-y-1/2 text-muted-foreground hover:text-foreground"
            >
              <X className="h-4 w-4" />
            </button>
          ) : null}
        </div>

        <select
          aria-label="Filter by order status"
          value={statusParam ?? ""}
          onChange={(e) => updateParam("status", e.target.value || undefined)}
          className="flex h-10 w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground"
        >
          <option value="">All order statuses</option>
          <option value="pending">Pending</option>
          <option value="confirmed">Confirmed</option>
          <option value="processing">Processing</option>
          <option value="shipped">Shipped</option>
          <option value="delivered">Delivered</option>
          <option value="cancelled">Cancelled</option>
        </select>

        <select
          aria-label="Filter by payment status"
          value={paymentParam ?? ""}
          onChange={(e) => updateParam("payment_status", e.target.value || undefined)}
          className="flex h-10 w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground"
        >
          <option value="">All payment statuses</option>
          <option value="pending">Pending</option>
          <option value="authorized">Authorized</option>
          <option value="paid">Paid</option>
          <option value="failed">Failed</option>
          <option value="refunded">Refunded</option>
          <option value="partially_refunded">Partially refunded</option>
        </select>

        <select
          aria-label="Filter by fulfilment status"
          value={fulfillmentParam ?? ""}
          onChange={(e) => updateParam("fulfillment_status", e.target.value || undefined)}
          className="flex h-10 w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground"
        >
          <option value="">All fulfilment statuses</option>
          <option value="unfulfilled">Unfulfilled</option>
          <option value="partially_fulfilled">Partially fulfilled</option>
          <option value="fulfilled">Fulfilled</option>
          <option value="cancelled">Cancelled</option>
        </select>

        {hasActiveFilters ? (
          <div className="sm:col-span-2 lg:col-span-4">
            <Button type="button" variant="ghost" size="sm" onClick={clearFilters}>
              <X className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Clear filters</span>
            </Button>
          </div>
        ) : null}
      </div>

      {ordersQuery.isError ? (
        <div className="flex flex-col items-start gap-3 rounded-xl border border-destructive/30 bg-red-50/60 p-6 text-sm text-destructive">
          <div className="flex items-center gap-2 font-medium">
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>Failed to load orders.</span>
          </div>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => void ordersQuery.refetch()}
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Retry</span>
          </Button>
        </div>
      ) : (
        <>
          <OrdersTable
            orders={ordersQuery.data?.items ?? []}
            isLoading={ordersQuery.isLoading}
          />

          {total > 0 ? (
            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border pt-4 text-sm text-muted-foreground">
              <span>
                Page {page} of {totalPages} ({total} total)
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
