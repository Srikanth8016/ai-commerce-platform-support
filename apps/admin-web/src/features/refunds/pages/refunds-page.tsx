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
import { RefundsTable } from "@/features/refunds/components/refunds-table";
import { useAdminRefunds } from "@/features/refunds/hooks/use-refunds";
import type { RefundStatus } from "@/features/refunds/types/refund.types";

const PAGE_SIZE = 20;

export function RefundsPage(): React.JSX.Element {
  const [searchParams, setSearchParams] = useSearchParams();
  const [orderIdInput, setOrderIdInput] = React.useState(
    searchParams.get("order_id") ?? "",
  );

  const page = Math.max(1, Number(searchParams.get("page") ?? "1") || 1);
  const offset = (page - 1) * PAGE_SIZE;

  const statusParam = (searchParams.get("status") as RefundStatus | null) || undefined;
  const orderIdParam = searchParams.get("order_id") || undefined;

  const applySearch = (event: React.FormEvent): void => {
    event.preventDefault();
    const next = new URLSearchParams(searchParams);
    const cleanedOrder = orderIdInput.trim();
    if (cleanedOrder) next.set("order_id", cleanedOrder);
    else next.delete("order_id");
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
    setOrderIdInput("");
    setSearchParams({}, { replace: true });
  };

  const refundsQuery = useAdminRefunds({
    limit: PAGE_SIZE,
    offset,
    status: statusParam,
    order_id: orderIdParam,
  });

  const hasActiveFilters = Boolean(statusParam || orderIdParam);
  const total = refundsQuery.data?.total ?? 0;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <div className="space-y-6">
      <div className="border-b border-border pb-6">
        <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
          Refunds
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Monitor refund requests, settlement status, and immutable financial transactions.
        </p>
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
            value={orderIdInput}
            onChange={(e) => setOrderIdInput(e.target.value)}
            placeholder="Filter by Order UUID..."
            aria-label="Filter by Order UUID"
            className="pl-9"
          />
        </div>

        <select
          aria-label="Filter by refund status"
          value={statusParam ?? ""}
          onChange={(e) => updateParam("status", e.target.value || undefined)}
          className="flex h-10 w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground"
        >
          <option value="">All refund statuses</option>
          <option value="pending">Pending</option>
          <option value="processing">Processing</option>
          <option value="succeeded">Succeeded</option>
          <option value="failed">Failed</option>
          <option value="cancelled">Cancelled</option>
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

      {refundsQuery.isError ? (
        <div className="flex flex-col items-start gap-3 rounded-xl border border-destructive/30 bg-red-50/60 p-6 text-sm text-destructive">
          <div className="flex items-center gap-2 font-medium">
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>Failed to load refunds.</span>
          </div>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => void refundsQuery.refetch()}
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Retry</span>
          </Button>
        </div>
      ) : (
        <>
          <RefundsTable
            refunds={refundsQuery.data?.items ?? []}
            isLoading={refundsQuery.isLoading}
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
