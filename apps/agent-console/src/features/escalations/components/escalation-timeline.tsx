import * as React from "react";
import {
  Activity,
  AlertTriangle,
  Bell,
  CheckCircle2,
  Info,
  Mail,
  UserCheck,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import type {
  EscalationTimelineEvent,
  EscalationTimelineEventType,
} from "@/features/escalations/types/escalation.types";
import { formatDateTime } from "@/lib/utils";

interface EscalationTimelineProps {
  events: EscalationTimelineEvent[];
}

const TIMELINE_META: Record<
  EscalationTimelineEventType,
  {
    label: string;
    variant: "default" | "secondary" | "success" | "warning" | "destructive";
    icon: React.ComponentType<{ className?: string }>;
  }
> = {
  escalation_created: {
    label: "Escalation Created",
    variant: "destructive",
    icon: AlertTriangle,
  },
  supervisor_notified: {
    label: "Supervisor Notified",
    variant: "warning",
    icon: Bell,
  },
  human_agent_assigned: {
    label: "Human Agent Assigned",
    variant: "default",
    icon: UserCheck,
  },
  human_agent_accepted: {
    label: "Human Agent Accepted",
    variant: "success",
    icon: UserCheck,
  },
  status_changed: {
    label: "Status Changed",
    variant: "secondary",
    icon: Activity,
  },
  customer_contacted: {
    label: "Customer Contacted",
    variant: "default",
    icon: Mail,
  },
  resolution_recorded: {
    label: "Resolution Recorded",
    variant: "success",
    icon: CheckCircle2,
  },
};

export function EscalationTimeline({
  events,
}: EscalationTimelineProps): React.JSX.Element {
  const sortedEvents = React.useMemo(() => {
    return [...events].sort(
      (a, b) => new Date(a.timestamp).getTime() - new Date(b.timestamp).getTime(),
    );
  }, [events]);

  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <CardTitle className="text-base">Escalation Timeline</CardTitle>
          <Badge variant={sortedEvents.length > 0 ? "success" : "secondary"}>
            {sortedEvents.length > 0 ? `${sortedEvents.length} events` : "No Events"}
          </Badge>
        </div>
        <CardDescription>
          Chronological handoff and resolution events recorded by the backend.
        </CardDescription>
      </CardHeader>
      <CardContent>
        {sortedEvents.length === 0 ? (
          <div className="flex items-start gap-2.5 rounded-lg border border-dashed border-border bg-muted/20 p-4 text-xs text-muted-foreground">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
            <span>
              No timeline events returned for this escalation. Events are never
              fabricated on the frontend.
            </span>
          </div>
        ) : (
          <ol aria-label="Escalation activity timeline" className="space-y-3">
            {sortedEvents.map((event) => {
              const meta = TIMELINE_META[event.event_type] ?? {
                label: event.event_type,
                variant: "secondary" as const,
                icon: Activity,
              };
              const Icon = meta.icon;
              return (
                <li
                  key={event.id}
                  className="rounded-lg border border-border bg-card p-3"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <Icon className="h-4 w-4 text-accent" aria-hidden="true" />
                      <Badge variant={meta.variant}>{meta.label}</Badge>
                      {event.actor_name ? (
                        <span className="text-xs font-medium text-foreground">
                          {event.actor_name}
                        </span>
                      ) : null}
                    </div>
                    <time
                      dateTime={event.timestamp}
                      className="text-xs text-muted-foreground"
                    >
                      {formatDateTime(event.timestamp)}
                    </time>
                  </div>
                  {event.details ? (
                    <p className="mt-1.5 text-xs text-muted-foreground">
                      {event.details}
                    </p>
                  ) : null}
                </li>
              );
            })}
          </ol>
        )}
      </CardContent>
    </Card>
  );
}
