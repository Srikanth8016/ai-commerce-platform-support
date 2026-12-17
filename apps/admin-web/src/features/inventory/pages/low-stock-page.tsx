import * as React from "react";
import { Link } from "react-router-dom";
import { AlertCircle, ArrowLeft, RefreshCw } from "lucide-react";

import { Button } from "@/components/ui/button";
import { InventoryTable } from "@/features/inventory/components/inventory-table";
import {
  useLowStockList,
  useOutOfStockList,
} from "@/features/inventory/hooks/use-inventory";

export function LowStockPage(): React.JSX.Element {
  const [tab, setTab] = React.useState<"low_stock" | "out_of_stock">("low_stock");

  const lowStockQuery = useLowStockList(1, 20, undefined, tab === "low_stock");
  const outOfStockQuery = useOutOfStockList(1, 20, undefined, tab === "out_of_stock");

  const activeQuery = tab === "low_stock" ? lowStockQuery : outOfStockQuery;

  return (
    <div className="space-y-6">
      <div>
        <Button asChild variant="ghost" size="sm" className="-ml-2 mb-2">
          <Link to="/inventory">
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>Back to Inventory</span>
          </Link>
        </Button>

        <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
          Low-Stock &amp; Out-of-Stock Monitoring
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Records where available quantity is at or below the backend reorder level.
        </p>
      </div>

      <div className="flex flex-wrap gap-2">
        <Button
          type="button"
          variant={tab === "low_stock" ? "default" : "outline"}
          size="sm"
          onClick={() => setTab("low_stock")}
        >
          Low Stock
        </Button>
        <Button
          type="button"
          variant={tab === "out_of_stock" ? "default" : "outline"}
          size="sm"
          onClick={() => setTab("out_of_stock")}
        >
          Out of Stock
        </Button>
      </div>

      {activeQuery.isError ? (
        <div className="flex flex-col items-start gap-3 rounded-xl border border-destructive/30 bg-red-50/60 p-6 text-sm text-destructive">
          <div className="flex items-center gap-2 font-medium">
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>Failed to load stock alerts.</span>
          </div>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => void activeQuery.refetch()}
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Retry</span>
          </Button>
        </div>
      ) : (
        <InventoryTable
          records={activeQuery.data?.items ?? []}
          isLoading={activeQuery.isLoading}
        />
      )}
    </div>
  );
}
