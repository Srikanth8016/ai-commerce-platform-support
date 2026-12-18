import * as React from "react";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Hand,
  MessageSquare,
  XCircle,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import type { AiConversationSummary } from "@/features/conversations/types/conversation.types";

interface ConversationKpiCardsProps {
  conversations: AiConversationSummary[];
  isLoading: boolean;
  isError: boolean;
}

interface KpiDefinition {
  label: string;
  value: string;
  helper: string;
  badgeText?: string;
  icon: React.ComponentType<{ className?: string }>;
}

export function ConversationKpiCards({
  conversations,
  isLoading,
  isError,
}: ConversationKpiCardsProps): React.JSX.Element {
  const hasLifecycleStatus = conversations.some(
    (item) => item.status !== undefined && item.status !== null,
  );

  const countByStatus = (target: string): string => {
    if (isError) return "—";
    if (!hasLifecycleStatus) return "Unavailable";
    return String(conversations.filter((item) => item.status === target).length);
  };

  const escalatedCount = (): string => {
    if (isError) return "—";
    const hasEscalationField = conversations.some(
      (item) => item.is_escalated !== undefined || item.status === "escalated",
    );
    if (!hasEscalationField) return "Unavailable";
    return String(
      conversations.filter(
        (item) => item.is_escalated || item.status === "escalated",
      ).length,
    );
  };

  const items: KpiDefinition[] = [
    {
      label: "Total Conversations",
      value: isError ? "—" : String(conversations.length),
      helper: "Authenticated user sessions from /api/v1/ai/conversations",
      badgeText: "Live (Own Scope)",
      icon: MessageSquare,
    },
    {
      label: "Active Conversations",
      value: countByStatus("active"),
      helper: hasLifecycleStatus
        ? "Currently active sessions"
        : "Lifecycle status not returned by backend",
      icon: Activity,
    },
    {
      label: "Completed Conversations",
      value: countByStatus("completed"),
      helper: hasLifecycleStatus
        ? "Resolved AI sessions"
        : "Lifecycle status not returned by backend",
      icon: CheckCircle2,
    },
    {
      label: "Failed Conversations",
      value: countByStatus("failed"),
      helper: hasLifecycleStatus
        ? "Sessions with terminal errors"
        : "Lifecycle status not returned by backend",
      icon: XCircle,
    },
    {
      label: "Escalated Conversations",
      value: escalatedCount(),
      helper: "Requires supervisor escalation telemetry",
      icon: AlertTriangle,
    },
    {
      label: "Awaiting Human Intervention",
      value: countByStatus("awaiting_human"),
      helper: "Requires human-in-the-loop queue endpoint",
      icon: Hand,
    },
  ];

  return (
    <section aria-label="Conversation monitoring metrics">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {items.map((item) => {
          const Icon = item.icon;
          return (
            <Card key={item.label}>
              <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                <CardTitle className="text-sm font-medium text-muted-foreground">
                  {item.label}
                </CardTitle>
                <Icon className="h-4 w-4 text-accent" aria-hidden="true" />
              </CardHeader>
              <CardContent>
                {isLoading ? (
                  <Skeleton className="h-7 w-24" />
                ) : (
                  <div className="flex items-center gap-2">
                    <span className="text-2xl font-bold text-foreground">
                      {item.value}
                    </span>
                    {item.badgeText ? (
                      <Badge variant="success" className="text-[10px]">
                        {item.badgeText}
                      </Badge>
                    ) : null}
                  </div>
                )}
                <p className="mt-1 text-xs text-muted-foreground">{item.helper}</p>
              </CardContent>
            </Card>
          );
        })}
      </div>
    </section>
  );
}
