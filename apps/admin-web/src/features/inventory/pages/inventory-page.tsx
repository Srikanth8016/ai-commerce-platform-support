import * as React from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  AlertCircle,
  AlertTriangle,
  ChevronLeft,
  ChevronRight,
  RefreshCw,
  Search,
  X,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { InventorySummaryCards } from "@/features/inventory/components/inventory-summary-cards";
import { InventoryTable } from "@/features/inventory/components/inventory-table";
import {
  useInventoryList,
  useInventorySummary,
} from "@/features/inventory/hooks/use-inventory";

const PAGE_SIZE = 20;

export function InventoryPage(): React.JSX.Element {
  const [searchParams, setSearchParams] = useSearchParams();
  const [warehouseInput, setWarehouseInput] = React.useState(
    searchParams.get("warehouse_code") ?? "",
  );

  const page = Math.max(1, Number(searchParams.get("page") ?? "1") || 1);
  const warehouseCode = searchParams.get("warehouse_code") || undefined;

  const summaryQuery = useInventorySummary(warehouseCode);
  const listQuery = useInventoryList({
    page,
    page_size: PAGE_SIZE,
    warehouse_code: warehouseCode,
  });

  const applyWarehouseFilter = (event: React.FormEvent): void => {
    event.preventDefault();
    const cleaned = warehouseInput.trim().toUpperCase();
    const next = new URLSearchParams(searchParams);
    if (cleaned) {
      next.set("warehouse_code", cleaned);
    } else {
      next.delete("warehouse_code");
    }
    next.set("page", "1");
    setSearchParams(next, { replace: true });
  };

  const clearFilters = (): void => {
    setWarehouseInput("");
    setSearchParams({}, { replace: true });
  };

  const goToPage = (nextPage: number): void => {
    const next = new URLSearchParams(searchParams);
    next.set("page", String(nextPage));
    setSearchParams(next, { replace: true });
  };

  const totalPages = listQuery.data?.total_pages ?? 1;

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 border-b border-border pb-6 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
            Inventory Management
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Monitor warehouse stock levels, reservations, reorder thresholds, and stock
            ledger movements.
          </p>
        </div>

        <Button asChild variant="outline">
          <Link to="/inventory/low-stock">
            <AlertTriangle className="h-4 w-4 text-warning" aria-hidden="true" />
            <span>Low-Stock Alerts</span>
          </Link>
        </Button>
      </div>

      <InventorySummaryCards
        summary={summaryQuery.data}
        isLoading={summaryQuery.isLoading}
        isError={summaryQuery.isError}
      />

      <form
        onSubmit={applyWarehouseFilter}
        className="flex flex-wrap items-center gap-3 rounded-xl border border-border bg-card p-4"
      >
        <div className="relative flex-1 sm:max-w-xs">
          <Search
            className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-muted-foreground"
            aria-hidden="true"
          />
          <Input
            value={warehouseInput}
            onChange={(e) => setWarehouseInput(e.target.value)}
            placeholder="Filter by warehouse code (e.g., DEFAULT)"
            aria-label="Filter by warehouse code"
            className="pl-9"
          />
        </div>
        <Button type="submit" variant="outline" size="sm">
          Apply
        </Button>
        {warehouseCode ? (
          <Button type="button" variant="ghost" size="sm" onClick={clearFilters}>
            <X className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Clear</span>
          </Button>
        ) : null}
      </form>

      {listQuery.isError ? (
        <div className="flex flex-col items-start gap-3 rounded-xl border border-destructive/30 bg-red-50/60 p-6 text-sm text-destructive">
          <div className="flex items-center gap-2 font-medium">
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>Failed to load inventory records.</span>
          </div>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => void listQuery.refetch()}
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Retry</span>
          </Button>
        </div>
      ) : (
        <>
          <InventoryTable
            records={listQuery.data?.items ?? []}
            isLoading={listQuery.isLoading}
          />

          {listQuery.data && listQuery.data.total > 0 ? (
            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border pt-4 text-sm text-muted-foreground">
              <span>
                Page {listQuery.data.page} of {Math.max(1, totalPages)} (
                {listQuery.data.total} total)
              </span>
              <div className="flex items-center gap-2">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={page <= 1}
                  onClick={() => goToPage(page - 1)}
                >
                  <ChevronLeft className="h-4 w-4" aria-hidden="true" />
                  <span>Previous</span>
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={page >= totalPages}
                  onClick={() => goToPage(page + 1)}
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
