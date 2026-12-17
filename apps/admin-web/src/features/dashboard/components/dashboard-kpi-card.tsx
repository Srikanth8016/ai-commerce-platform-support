import * as React from "react";
import { AlertCircle } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";

export interface DashboardKpiCardProps {
  title: string;
  value: string | null;
  subtitle?: string;
  icon: React.ComponentType<{ className?: string }>;
  isLoading?: boolean;
  isError?: boolean;
  unavailableReason?: string;
  badgeText?: string;
  badgeVariant?: "default" | "secondary" | "success" | "warning" | "destructive";
}

export function DashboardKpiCard({
  title,
  value,
  subtitle,
  icon: Icon,
  isLoading = false,
  isError = false,
  unavailableReason,
  badgeText,
  badgeVariant = "secondary",
}: DashboardKpiCardProps): React.JSX.Element {
  return (
    <Card className="min-w-0">
      <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
        <CardTitle className="text-sm font-medium text-muted-foreground">{title}</CardTitle>
        <Icon className="h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
      </CardHeader>
      <CardContent className="space-y-1.5">
        {isLoading ? (
          <>
            <Skeleton className="h-8 w-24" />
            <Skeleton className="h-3.5 w-32" />
          </>
        ) : isError ? (
          <div className="flex items-center gap-1.5 text-sm text-destructive">
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>Failed to load</span>
          </div>
        ) : unavailableReason ? (
          <>
            <p className="text-lg font-semibold text-muted-foreground">—</p>
            <p className="text-xs text-muted-foreground">{unavailableReason}</p>
          </>
        ) : (
          <>
            <div className="flex flex-wrap items-baseline gap-2">
              <p className="truncate text-2xl font-bold tracking-tight text-foreground">
                {value ?? "—"}
              </p>
              {badgeText ? <Badge variant={badgeVariant}>{badgeText}</Badge> : null}
            </div>
            {subtitle ? <p className="text-xs text-muted-foreground">{subtitle}</p> : null}
          </>
        )}
      </CardContent>
    </Card>
  );
}
