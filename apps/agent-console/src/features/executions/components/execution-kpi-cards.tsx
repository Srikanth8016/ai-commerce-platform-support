import * as React from "react";
import {
  Activity,
  CheckCircle2,
  Clock,
  Hand,
  Wrench,
  XCircle,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import type { ToolExecutionOverviewMetrics } from "@/features/executions/types/execution.types";
import { formatDurationMs } from "@/features/executions/utils/mask-sensitive-data";

interface ExecutionKpiCardsProps {
  overview?: ToolExecutionOverviewMetrics;
  isLoading: boolean;
  isSupported: boolean;
}

export function ExecutionKpiCards({
  overview,
  isLoading,
  isSupported,
}: ExecutionKpiCardsProps): React.JSX.Element {
  const displayValue = (val: number | string | null | undefined): string => {
    if (!isSupported || !overview) return "Unavailable";
    if (val === null || val === undefined) return "—";
    return String(val);
  };

  const cards = [
    {
      label: "Total Tool Executions",
      value: displayValue(overview?.total),
      helper: isSupported
        ? "Authoritative backend count"
        : "Requires /api/v1/admin/ai/executions",
      icon: Wrench,
    },
    {
      label: "Successful Executions",
      value: displayValue(overview?.succeeded),
      helper: "Confirmed completed tool calls",
      icon: CheckCircle2,
    },
    {
      label: "Failed Executions",
      value: displayValue(overview?.failed),
      helper: "Executions requiring investigation",
      icon: XCircle,
    },
    {
      label: "Running Executions",
      value: displayValue(overview?.running),
      helper: "Currently in-flight tool calls",
      icon: Activity,
    },
    {
      label: "Pending Approval",
      value: displayValue(overview?.pending_approval),
      helper: "Awaiting human-in-the-loop approval",
      icon: Hand,
    },
    {
      label: "Average Duration",
      value:
        !isSupported || !overview
          ? "Unavailable"
          : formatDurationMs(overview.average_duration_ms),
      helper: "Mean execution latency",
      icon: Clock,
    },
  ];

  return (
    <section aria-label="Tool execution overview metrics" className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {cards.map((card) => {
          const Icon = card.icon;
          return (
            <Card key={card.label}>
              <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                <CardTitle className="text-sm font-medium text-muted-foreground">
                  {card.label}
                </CardTitle>
                <Icon className="h-4 w-4 text-accent" aria-hidden="true" />
              </CardHeader>
              <CardContent>
                {isLoading ? (
                  <Skeleton className="h-7 w-24" />
                ) : (
                  <p className="text-2xl font-bold text-foreground">{card.value}</p>
                )}
                <p className="mt-1 text-xs text-muted-foreground">{card.helper}</p>
              </CardContent>
            </Card>
          );
        })}
      </div>

      {isSupported && overview && overview.top_tools.length > 0 ? (
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">
              Most Frequently Executed Tools
            </CardTitle>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-2">
            {overview.top_tools.map((tool) => (
              <Badge key={tool.tool_name} variant="secondary" className="gap-1.5">
                <span className="font-mono">{tool.tool_name}</span>
                <span className="text-foreground font-semibold">{tool.count}</span>
              </Badge>
            ))}
          </CardContent>
        </Card>
      ) : null}
    </section>
  );
}
