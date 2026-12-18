import * as React from "react";
import {
  CheckCircle2,
  Clock,
  Flame,
  Hourglass,
  Timer,
  XCircle,
} from "lucide-react";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import type { ApprovalOverviewMetrics } from "@/features/approvals/types/approval.types";

interface ApprovalKpiCardsProps {
  overview?: ApprovalOverviewMetrics;
  isLoading: boolean;
  isSupported: boolean;
}

export function ApprovalKpiCards({
  overview,
  isLoading,
  isSupported,
}: ApprovalKpiCardsProps): React.JSX.Element {
  const displayValue = (val: number | null | undefined): string => {
    if (!isSupported || !overview) return "Unavailable";
    if (val === null || val === undefined) return "—";
    return String(val);
  };

  const cards = [
    {
      label: "Pending Approvals",
      value: displayValue(overview?.pending),
      helper: isSupported
        ? "Awaiting supervisor decision"
        : "Requires /api/v1/admin/ai/approvals",
      icon: Clock,
    },
    {
      label: "Approved Requests",
      value: displayValue(overview?.approved),
      helper: "Authorized by supervisors",
      icon: CheckCircle2,
    },
    {
      label: "Rejected Requests",
      value: displayValue(overview?.rejected),
      helper: "Denied with recorded reason",
      icon: XCircle,
    },
    {
      label: "Expired Requests",
      value: displayValue(overview?.expired),
      helper: "Timed out before review",
      icon: Hourglass,
    },
    {
      label: "Urgent Review",
      value: displayValue(overview?.urgent),
      helper: "High-severity pending actions",
      icon: Flame,
    },
    {
      label: "Average Approval Time",
      value:
        !isSupported || !overview
          ? "Unavailable"
          : overview.average_approval_minutes !== null
            ? `${overview.average_approval_minutes.toFixed(1)} min`
            : "—",
      helper: "Mean decision turnaround",
      icon: Timer,
    },
  ];

  return (
    <section aria-label="Approval center overview metrics">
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
    </section>
  );
}
