import * as React from "react";
import { ArrowRight, ArrowRightLeft, Info } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import type { AgentHandoffRecord } from "@/features/conversations/types/conversation.types";
import { formatDateTime } from "@/lib/utils";

interface AgentHandoffFlowProps {
  handoffs?: AgentHandoffRecord[];
}

export function AgentHandoffFlow({
  handoffs,
}: AgentHandoffFlowProps): React.JSX.Element {
  const hasHandoffs = Array.isArray(handoffs) && handoffs.length > 0;

  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <ArrowRightLeft className="h-4 w-4 text-accent" aria-hidden="true" />
            <CardTitle className="text-base">Agent Handoff Flow</CardTitle>
          </div>
          <Badge variant={hasHandoffs ? "success" : "secondary"}>
            {hasHandoffs ? `${handoffs.length} handoffs` : "No Handoffs"}
          </Badge>
        </div>
        <CardDescription>
          Transitions between specialized agents and supervisor routing decisions.
        </CardDescription>
      </CardHeader>
      <CardContent>
        {!hasHandoffs ? (
          <div className="flex items-start gap-2.5 rounded-lg border border-dashed border-border bg-muted/20 p-4 text-sm text-muted-foreground">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
            <p className="text-xs">
              No agent handoff transitions recorded for this conversation. Multi-agent
              handoff metadata will appear here once LangGraph supervisor routing is
              exposed by the backend.
            </p>
          </div>
        ) : (
          <ol aria-label="Agent handoff transitions" className="space-y-3">
            {handoffs.map((handoff) => (
              <li
                key={handoff.id}
                className="rounded-lg border border-border bg-card p-3"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant="secondary">{handoff.previous_agent}</Badge>
                    <ArrowRight
                      className="h-3.5 w-3.5 text-muted-foreground"
                      aria-hidden="true"
                    />
                    <Badge variant="default">{handoff.next_agent}</Badge>
                    {handoff.result ? (
                      <Badge variant="success">{handoff.result}</Badge>
                    ) : null}
                  </div>
                  <time
                    dateTime={handoff.timestamp}
                    className="text-xs text-muted-foreground"
                  >
                    {formatDateTime(handoff.timestamp)}
                  </time>
                </div>
                {handoff.reason ? (
                  <p className="mt-2 text-xs text-muted-foreground">
                    Reason: {handoff.reason}
                  </p>
                ) : null}
              </li>
            ))}
          </ol>
        )}
      </CardContent>
    </Card>
  );
}
