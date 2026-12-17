import * as React from "react";
import { Link } from "react-router-dom";
import { AlertCircle, AlertTriangle, ArrowRight, Boxes, RefreshCw } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import type {
  InventoryRecord,
  InventorySummaryResponse,
} from "@/features/dashboard/types/dashboard.types";
import { formatNumber } from "@/lib/utils";

interface InventoryAlertsProps {
  summary?: InventorySummaryResponse;
  lowStockItems: InventoryRecord[];
  outOfStockItems: InventoryRecord[];
  isLoading: boolean;
  isError: boolean;
  hasPermission: boolean;
  onRetry?: () => void;
}

export function InventoryAlerts({
  summary,
  lowStockItems,
  outOfStockItems,
  isLoading,
  isError,
  hasPermission,
  onRetry,
}: InventoryAlertsProps): React.JSX.Element {
  const combinedAlerts = React.useMemo(() => {
    const outIds = new Set(outOfStockItems.map((item) => item.id));
    const filteredLow = lowStockItems.filter((item) => !outIds.has(item.id));
    return [
      ...outOfStockItems.map((item) => ({ item, kind: "out_of_stock" as const })),
      ...filteredLow.map((item) => ({ item, kind: "low_stock" as const })),
    ].slice(0, 6);
  }, [lowStockItems, outOfStockItems]);

  return (
    <Card className="min-w-0">
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Boxes className="h-4 w-4 text-accent" aria-hidden="true" />
            <CardTitle className="text-base">Inventory Alerts</CardTitle>
          </div>
          {!isLoading && !isError && hasPermission && summary ? (
            <div className="flex flex-wrap items-center gap-1.5">
              <Badge variant={summary.out_of_stock_count > 0 ? "destructive" : "secondary"}>
                {formatNumber(summary.out_of_stock_count)} out of stock
              </Badge>
              <Badge variant={summary.low_stock_count > 0 ? "warning" : "secondary"}>
                {formatNumber(summary.low_stock_count)} low stock
              </Badge>
              <Link
                to="/inventory/low-stock"
                className="inline-flex items-center gap-1 text-xs font-medium text-accent hover:underline"
              >
                <span>View all</span>
                <ArrowRight className="h-3 w-3" aria-hidden="true" />
              </Link>
            </div>
          ) : null}
        </div>
        <CardDescription>
          Warehouse alerts from /api/v1/inventory/summary, /low-stock, and /out-of-stock
        </CardDescription>
      </CardHeader>

      <CardContent>
        {!hasPermission ? (
          <p className="text-sm text-muted-foreground">
            Requires <code className="rounded bg-muted px-1 py-0.5 text-xs">inventory:read</code>{" "}
            permission to view inventory alerts.
          </p>
        ) : isLoading ? (
          <div className="space-y-3" aria-label="Loading inventory alerts">
            <Skeleton className="h-12 w-full" />
            <Skeleton className="h-12 w-full" />
          </div>
        ) : isError ? (
          <div className="flex flex-col items-start gap-3 rounded-lg border border-destructive/30 bg-red-50/60 p-4 text-sm text-destructive">
            <div className="flex items-center gap-2">
              <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>Unable to load inventory alerts.</span>
            </div>
            {onRetry ? (
              <Button type="button" variant="outline" size="sm" onClick={onRetry}>
                <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Retry</span>
              </Button>
            ) : null}
          </div>
        ) : combinedAlerts.length === 0 ? (
          <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-border py-8 text-center">
            <Boxes className="mb-2 h-8 w-8 text-emerald-600/70" aria-hidden="true" />
            <p className="text-sm font-medium text-foreground">All stock levels healthy</p>
            <p className="mt-1 text-xs text-muted-foreground">
              {summary
                ? `${formatNumber(summary.total_available)} available units across ${formatNumber(summary.total_records)} records.`
                : "No low-stock or out-of-stock alerts."}
            </p>
          </div>
        ) : (
          <ul className="space-y-2.5">
            {combinedAlerts.map(({ item, kind }) => (
              <li
                key={item.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border p-3 text-sm"
              >
                <div className="min-w-0 space-y-0.5">
                  <div className="flex items-center gap-2">
                    <AlertTriangle
                      className={
                        kind === "out_of_stock"
                          ? "h-4 w-4 shrink-0 text-destructive"
                          : "h-4 w-4 shrink-0 text-warning"
                      }
                      aria-hidden="true"
                    />
                    <span className="truncate font-mono text-xs font-medium text-foreground">
                      Product {item.product_id.slice(0, 8)}…
                    </span>
                    <Badge variant="secondary">{item.warehouse_code}</Badge>
                  </div>
                  <p className="text-xs text-muted-foreground">
                    Available: {formatNumber(item.available_quantity)} · Reorder level:{" "}
                    {formatNumber(item.reorder_level)}
                  </p>
                </div>

                <Badge variant={kind === "out_of_stock" ? "destructive" : "warning"}>
                  {kind === "out_of_stock" ? "Out of stock" : "Low stock"}
                </Badge>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}
