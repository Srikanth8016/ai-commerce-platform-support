import * as React from "react";
import {
  Activity,
  AlertTriangle,
  ArrowRightLeft,
  CheckCircle2,
  Hand,
  Info,
  Play,
  Wrench,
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
  OrchestrationEvent,
  OrchestrationEventType,
} from "@/features/conversations/types/conversation.types";
import { formatDateTime } from "@/lib/utils";

interface AgentActivityTimelineProps {
  events?: OrchestrationEvent[];
}

const EVENT_METADATA: Record<
  OrchestrationEventType,
  {
    label: string;
    variant: "default" | "secondary" | "success" | "warning" | "destructive";
    icon: React.ComponentType<{ className?: string }>;
  }
> = {
  agent_started: { label: "Agent Started", variant: "secondary", icon: Play },
  agent_completed: { label: "Agent Completed", variant: "success", icon: CheckCircle2 },
  agent_handoff: { label: "Agent Handoff", variant: "default", icon: ArrowRightLeft },
  tool_requested: { label: "Tool Requested", variant: "secondary", icon: Wrench },
  tool_completed: { label: "Tool Completed", variant: "success", icon: Wrench },
  human_intervention_requested: {
    label: "Human Intervention Requested",
    variant: "warning",
    icon: Hand,
  },
  conversation_escalated: {
    label: "Conversation Escalated",
    variant: "destructive",
    icon: AlertTriangle,
  },
  conversation_resolved: {
    label: "Conversation Resolved",
    variant: "success",
    icon: CheckCircle2,
  },
};

export function AgentActivityTimeline({
  events,
}: AgentActivityTimelineProps): React.JSX.Element {
  const hasEvents = Array.isArray(events) && events.length > 0;

  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Activity className="h-4 w-4 text-accent" aria-hidden="true" />
            <CardTitle className="text-base">Agent Activity Timeline</CardTitle>
          </div>
          <Badge variant={hasEvents ? "success" : "secondary"}>
            {hasEvents ? `${events.length} events` : "Telemetry Pending"}
          </Badge>
        </div>
        <CardDescription>
          Chronological orchestration events, tool invocations, and escalation markers.
        </CardDescription>
      </CardHeader>
      <CardContent>
        {!hasEvents ? (
          <div className="flex items-start gap-2.5 rounded-lg border border-dashed border-border bg-muted/20 p-4 text-sm text-muted-foreground">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
            <div className="space-y-1">
              <p className="font-medium text-foreground">
                No orchestration events returned by the backend
              </p>
              <p className="text-xs">
                LangGraph execution events (agent starts, tool calls, and resolution
                markers) are not yet emitted by{" "}
                <code className="rounded bg-muted px-1">/api/v1/ai/conversations</code>.
                Events are never fabricated without backend telemetry.
              </p>
            </div>
          </div>
        ) : (
          <ol aria-label="Agent orchestration activity timeline" className="space-y-3">
            {events.map((event) => {
              const meta = EVENT_METADATA[event.event_type] ?? {
                label: event.event_type,
                variant: "secondary" as const,
                icon: Activity,
              };
              const Icon = meta.icon;
              return (
                <li
                  key={event.id}
                  className="flex flex-col gap-1.5 rounded-lg border border-border bg-card p-3"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <Icon className="h-4 w-4 text-accent" aria-hidden="true" />
                      <Badge variant={meta.variant}>{meta.label}</Badge>
                      {event.agent_name ? (
                        <span className="text-xs font-medium text-foreground">
                          {event.agent_name}
                        </span>
                      ) : null}
                      {event.tool_name ? (
                        <code className="rounded bg-muted px-1.5 py-0.5 text-xs">
                          {event.tool_name}
                        </code>
                      ) : null}
                    </div>
                    <time
                      dateTime={event.timestamp}
                      className="text-xs text-muted-foreground"
                    >
                      {formatDateTime(event.timestamp)}
                    </time>
                  </div>
                  <p className="text-xs text-muted-foreground">{event.summary}</p>
                </li>
              );
            })}
          </ol>
        )}
      </CardContent>
    </Card>
  );
}
