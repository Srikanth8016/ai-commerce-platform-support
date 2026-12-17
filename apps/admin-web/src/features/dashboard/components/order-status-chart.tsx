import * as React from "react";
import { AlertCircle, BarChart3, RefreshCw } from "lucide-react";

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
import type { OrderStatusCount } from "@/features/dashboard/types/dashboard.types";
import { formatCurrency, formatNumber } from "@/lib/utils";

interface OrderStatusChartProps {
  items: OrderStatusCount[];
  currency?: string | null;
  isLoading: boolean;
  isError: boolean;
  hasPermission: boolean;
  onRetry?: () => void;
}

const STATUS_BAR_COLOR: Record<string, string> = {
  pending: "bg-amber-500",
  confirmed: "bg-sky-500",
  processing: "bg-indigo-500",
  shipped: "bg-violet-500",
  delivered: "bg-emerald-500",
  cancelled: "bg-rose-500",
  refunded: "bg-slate-500",
};

function formatStatusLabel(status: string): string {
  return status
    .replace(/_/g, " ")
    .replace(/\b\w/g, (char) => char.toUpperCase());
}

export function OrderStatusChart({
  items,
  currency,
  isLoading,
  isError,
  hasPermission,
  onRetry,
}: OrderStatusChartProps): React.JSX.Element {
  const maxCount = React.useMemo(() => {
    return items.reduce((max, item) => Math.max(max, item.count), 0);
  }, [items]);

  const totalCount = React.useMemo(() => {
    return items.reduce((sum, item) => sum + item.count, 0);
  }, [items]);

  return (
    <Card className="min-w-0">
      <CardHeader>
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <BarChart3 className="h-4 w-4 text-accent" aria-hidden="true" />
            <CardTitle className="text-base">Orders by Status</CardTitle>
          </div>
          {!isLoading && !isError && hasPermission ? (
            <Badge variant="secondary">{formatNumber(totalCount)} total</Badge>
          ) : null}
        </div>
        <CardDescription>
          Live distribution from GET /api/v1/admin/orders/summary
        </CardDescription>
      </CardHeader>

      <CardContent>
        {!hasPermission ? (
          <p className="text-sm text-muted-foreground">
            Requires <code className="rounded bg-muted px-1 py-0.5 text-xs">orders:read</code>{" "}
            permission to view order analytics.
          </p>
        ) : isLoading ? (
          <div className="space-y-3" aria-label="Loading order status chart">
            <Skeleton className="h-6 w-full" />
            <Skeleton className="h-6 w-5/6" />
            <Skeleton className="h-6 w-4/6" />
          </div>
        ) : isError ? (
          <div className="flex flex-col items-start gap-3 rounded-lg border border-destructive/30 bg-red-50/60 p-4 text-sm text-destructive">
            <div className="flex items-center gap-2">
              <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>Unable to load order status distribution.</span>
            </div>
            {onRetry ? (
              <Button type="button" variant="outline" size="sm" onClick={onRetry}>
                <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Retry</span>
              </Button>
            ) : null}
          </div>
        ) : items.length === 0 ? (
          <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-border py-8 text-center">
            <BarChart3 className="mb-2 h-8 w-8 text-muted-foreground/60" aria-hidden="true" />
            <p className="text-sm font-medium text-foreground">No order data available</p>
            <p className="mt-1 text-xs text-muted-foreground">
              Order status counts will appear here once orders are placed.
            </p>
          </div>
        ) : (
          <div
            className="space-y-3"
            role="img"
            aria-label={`Order status distribution across ${items.length} statuses`}
          >
            {items.map((item) => {
              const widthPct =
                maxCount > 0 ? Math.max(4, Math.round((item.count / maxCount) * 100)) : 0;
              const barColor =
                STATUS_BAR_COLOR[item.status.toLowerCase()] ?? "bg-primary";
              return (
                <div key={item.status} className="space-y-1">
                  <div className="flex items-center justify-between gap-2 text-xs">
                    <span className="font-medium text-foreground">
                      {formatStatusLabel(item.status)}
                    </span>
                    <span className="text-muted-foreground">
                      {formatNumber(item.count)} orders ·{" "}
                      {formatCurrency(item.total_amount, currency)}
                    </span>
                  </div>
                  <div className="h-2.5 w-full overflow-hidden rounded-full bg-muted">
                    <div
                      className={`h-full rounded-full transition-all ${barColor}`}
                      style={{ width: `${widthPct}%` }}
                      title={`${formatStatusLabel(item.status)}: ${item.count} orders`}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
