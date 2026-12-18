import * as React from "react";
import {
  Activity,
  CheckCircle2,
  Hand,
  Info,
  Play,
  ShieldCheck,
  Wrench,
  XCircle,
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
  ToolExecutionTraceEvent,
  ToolExecutionTraceEventType,
} from "@/features/executions/types/execution.types";
import { formatDurationMs } from "@/features/executions/utils/mask-sensitive-data";
import { formatDateTime } from "@/lib/utils";

interface ExecutionTraceViewerProps {
  events: ToolExecutionTraceEvent[];
}

const TRACE_EVENT_META: Record<
  ToolExecutionTraceEventType,
  {
    label: string;
    variant: "default" | "secondary" | "success" | "warning" | "destructive";
    icon: React.ComponentType<{ className?: string }>;
  }
> = {
  agent_started: { label: "Agent Started", variant: "secondary", icon: Play },
  tool_selected: { label: "Tool Selected", variant: "secondary", icon: Wrench },
  tool_invocation_requested: {
    label: "Tool Invocation Requested",
    variant: "default",
    icon: Wrench,
  },
  authorization_checked: {
    label: "Authorization Checked",
    variant: "secondary",
    icon: ShieldCheck,
  },
  approval_requested: {
    label: "Approval Requested",
    variant: "warning",
    icon: Hand,
  },
  tool_execution_started: {
    label: "Tool Execution Started",
    variant: "default",
    icon: Activity,
  },
  tool_execution_completed: {
    label: "Tool Execution Completed",
    variant: "success",
    icon: CheckCircle2,
  },
  tool_execution_failed: {
    label: "Tool Execution Failed",
    variant: "destructive",
    icon: XCircle,
  },
  agent_resumed: { label: "Agent Resumed", variant: "secondary", icon: Play },
  agent_completed: { label: "Agent Completed", variant: "success", icon: CheckCircle2 },
};

export function ExecutionTraceViewer({
  events,
}: ExecutionTraceViewerProps): React.JSX.Element {
  const sortedEvents = React.useMemo(() => {
    return [...events].sort(
      (a, b) => new Date(a.timestamp).getTime() - new Date(b.timestamp).getTime(),
    );
  }, [events]);

  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Activity className="h-4 w-4 text-accent" aria-hidden="true" />
            <CardTitle className="text-base">Execution Trace Viewer</CardTitle>
          </div>
          <Badge variant={sortedEvents.length > 0 ? "success" : "secondary"}>
            {sortedEvents.length > 0 ? `${sortedEvents.length} trace events` : "No Trace"}
          </Badge>
        </div>
        <CardDescription>
          Chronological tool execution trace emitted by the backend orchestration
          pipeline.
        </CardDescription>
      </CardHeader>
      <CardContent>
        {sortedEvents.length === 0 ? (
          <div className="flex items-start gap-2.5 rounded-lg border border-dashed border-border bg-muted/20 p-4 text-sm text-muted-foreground">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
            <p className="text-xs">
              No trace events were returned for this execution. Trace steps are never
              inferred or manufactured without backend evidence.
            </p>
          </div>
        ) : (
          <ol aria-label="Tool execution trace timeline" className="space-y-3">
            {sortedEvents.map((event) => {
              const meta = TRACE_EVENT_META[event.event_type] ?? {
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
                      <Badge variant="secondary">{event.status}</Badge>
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
                      {event.duration_ms !== null ? (
                        <span className="text-xs text-muted-foreground">
                          ({formatDurationMs(event.duration_ms)})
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
                  {event.error_details ? (
                    <p className="mt-2 rounded bg-red-50/70 px-2.5 py-1.5 text-xs text-destructive">
                      {event.error_details}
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
