import * as React from "react";
import {
  AlertTriangle,
  Bot,
  CheckSquare,
  FileText,
  ShieldAlert,
  User,
  Wrench,
  XCircle,
} from "lucide-react";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import type { AuditOverviewMetrics } from "@/features/audit-logs/types/audit.types";

interface AuditKpiCardsProps {
  overview?: AuditOverviewMetrics;
  isLoading: boolean;
  isSupported: boolean;
}

export function AuditKpiCards({
  overview,
  isLoading,
  isSupported,
}: AuditKpiCardsProps): React.JSX.Element {
  const displayValue = (val: number | null | undefined): string => {
    if (!isSupported || !overview) return "Unavailable";
    if (val === null || val === undefined) return "—";
    return String(val);
  };

  const cards = [
    {
      label: "Total Audit Events",
      value: displayValue(overview?.total),
      helper: isSupported
        ? "Authoritative backend count"
        : "Requires /api/v1/admin/ai/audit-logs",
      icon: FileText,
    },
    {
      label: "Agent-Initiated Actions",
      value: displayValue(overview?.agent_initiated),
      helper: "Events triggered by AI agents",
      icon: Bot,
    },
    {
      label: "Human-Initiated Actions",
      value: displayValue(overview?.human_initiated),
      helper: "Supervisor & operator actions",
      icon: User,
    },
    {
      label: "Tool Execution Events",
      value: displayValue(overview?.tool_executions),
      helper: "Logged tool calls & outcomes",
      icon: Wrench,
    },
    {
      label: "Approval Decisions",
      value: displayValue(overview?.approval_decisions),
      helper: "HITL approvals and rejections",
      icon: CheckSquare,
    },
    {
      label: "Escalation Events",
      value: displayValue(overview?.escalations),
      helper: "Handoff & escalation records",
      icon: AlertTriangle,
    },
    {
      label: "Failed or Denied",
      value: displayValue(overview?.failed_or_denied),
      helper: "Rejected, failed, or blocked actions",
      icon: XCircle,
    },
    {
      label: "Security Events",
      value: displayValue(overview?.security_events),
      helper: "Authorization & policy alerts",
      icon: ShieldAlert,
    },
  ];

  return (
    <section aria-label="Audit overview metrics">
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
    </section>
  );
}
