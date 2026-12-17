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
import { formatNumber } from "@/lib/utils";

export interface DistributionBarItem {
  label: string;
  count: number;
  colorClass?: string;
}

interface DistributionBarCardProps {
  title: string;
  description: string;
  items: DistributionBarItem[];
  totalCount?: number;
  isLoading: boolean;
  isError: boolean;
  hasPermission: boolean;
  requiredPermissionLabel: string;
  emptyMessage: string;
  onRetry?: () => void;
}

export function DistributionBarCard({
  title,
  description,
  items,
  totalCount,
  isLoading,
  isError,
  hasPermission,
  requiredPermissionLabel,
  emptyMessage,
  onRetry,
}: DistributionBarCardProps): React.JSX.Element {
  const maxCount = React.useMemo(
    () => items.reduce((max, item) => Math.max(max, item.count), 0),
    [items],
  );

  return (
    <Card className="min-w-0">
      <CardHeader>
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <BarChart3 className="h-4 w-4 text-accent" aria-hidden="true" />
            <CardTitle className="text-base">{title}</CardTitle>
          </div>
          {!isLoading && !isError && hasPermission && typeof totalCount === "number" ? (
            <Badge variant="secondary">{formatNumber(totalCount)} total</Badge>
          ) : null}
        </div>
        <CardDescription>{description}</CardDescription>
      </CardHeader>

      <CardContent>
        {!hasPermission ? (
          <p className="text-sm text-muted-foreground">
            Requires{" "}
            <code className="rounded bg-muted px-1 py-0.5 text-xs">
              {requiredPermissionLabel}
            </code>{" "}
            permission.
          </p>
        ) : isLoading ? (
          <div className="space-y-3" aria-label={`Loading ${title}`}>
            <Skeleton className="h-6 w-full" />
            <Skeleton className="h-6 w-5/6" />
            <Skeleton className="h-6 w-4/6" />
          </div>
        ) : isError ? (
          <div className="flex flex-col items-start gap-3 rounded-lg border border-destructive/30 bg-red-50/60 p-4 text-sm text-destructive">
            <div className="flex items-center gap-2">
              <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>Failed to load {title.toLowerCase()}.</span>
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
            <BarChart3
              className="mb-2 h-8 w-8 text-muted-foreground/60"
              aria-hidden="true"
            />
            <p className="text-sm font-medium text-foreground">{emptyMessage}</p>
          </div>
        ) : (
          <div
            className="space-y-3"
            role="img"
            aria-label={`${title} across ${items.length} categories`}
          >
            {items.map((item) => {
              const widthPct =
                maxCount > 0 ? Math.max(4, Math.round((item.count / maxCount) * 100)) : 0;
              return (
                <div key={item.label} className="space-y-1">
                  <div className="flex items-center justify-between gap-2 text-xs">
                    <span className="font-medium capitalize text-foreground">
                      {item.label.replace(/_/g, " ")}
                    </span>
                    <span className="text-muted-foreground">
                      {formatNumber(item.count)}
                    </span>
                  </div>
                  <div className="h-2.5 w-full overflow-hidden rounded-full bg-muted">
                    <div
                      className={`h-full rounded-full transition-all ${item.colorClass ?? "bg-primary"}`}
                      style={{ width: `${widthPct}%` }}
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
