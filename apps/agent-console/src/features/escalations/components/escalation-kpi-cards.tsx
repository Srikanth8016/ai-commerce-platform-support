import * as React from "react";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Clock,
  Flame,
  Timer,
  UserCheck,
  UserX,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import type { EscalationOverviewMetrics } from "@/features/escalations/types/escalation.types";

interface EscalationKpiCardsProps {
  overview?: EscalationOverviewMetrics;
  isLoading: boolean;
  isSupported: boolean;
}

export function EscalationKpiCards({
  overview,
  isLoading,
  isSupported,
}: EscalationKpiCardsProps): React.JSX.Element {
  const displayValue = (val: number | null | undefined): string => {
    if (!isSupported || !overview) return "Unavailable";
    if (val === null || val === undefined) return "—";
    return String(val);
  };

  const cards = [
    {
      label: "Total Escalations",
      value: displayValue(overview?.total),
      helper: isSupported
        ? "All recorded escalations"
        : "Requires /api/v1/admin/ai/escalations",
      icon: AlertTriangle,
    },
    {
      label: "Open Escalations",
      value: displayValue(overview?.open),
      helper: "Newly escalated, awaiting triage",
      icon: Clock,
    },
    {
      label: "Unassigned Escalations",
      value: displayValue(overview?.unassigned),
      helper: "Needs supervisor assignment",
      icon: UserX,
    },
    {
      label: "Assigned Escalations",
      value: displayValue(overview?.assigned),
      helper: "Assigned to support agents",
      icon: UserCheck,
    },
    {
      label: "In-Progress Escalations",
      value: displayValue(overview?.in_progress),
      helper: "Actively handled by humans",
      icon: Activity,
    },
    {
      label: "Resolved Escalations",
      value: displayValue(overview?.resolved),
      helper: "Completed human resolutions",
      icon: CheckCircle2,
    },
    {
      label: "Critical Escalations",
      value: displayValue(overview?.critical),
      helper: "Highest severity queue items",
      icon: Flame,
    },
    {
      label: "Avg Resolution Time",
      value:
        !isSupported || !overview
          ? "Unavailable"
          : overview.average_resolution_minutes !== null
            ? `${overview.average_resolution_minutes.toFixed(1)} min`
            : "—",
      helper: "Mean time to human resolution",
      icon: Timer,
    },
  ];

  return (
    <section aria-label="Escalation overview metrics" className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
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

      {isSupported &&
      overview?.agent_workload &&
      overview.agent_workload.length > 0 ? (
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">
              Agent Workload
            </CardTitle>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-2">
            {overview.agent_workload.map((agent) => (
              <Badge key={agent.id} variant="secondary" className="gap-1.5">
                <span>{agent.name}</span>
                <span className="font-semibold text-foreground">
                  {agent.active_escalations_count ?? 0} active
                </span>
              </Badge>
            ))}
          </CardContent>
        </Card>
      ) : null}
    </section>
  );
}
