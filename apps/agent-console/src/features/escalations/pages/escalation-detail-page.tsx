import * as React from "react";
import { Link, useParams } from "react-router-dom";
import { AlertCircle, ArrowLeft, Bot, Info, RefreshCw } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import {
  EscalationPriorityBadge,
  EscalationStatusBadge,
} from "@/features/escalations/components/escalation-badges";
import { EscalationTimeline } from "@/features/escalations/components/escalation-timeline";
import { EscalationWorkflowPanel } from "@/features/escalations/components/escalation-workflow-panel";
import { useEscalationDetail } from "@/features/escalations/hooks/use-escalations";
import { formatDateTime } from "@/lib/utils";

export function EscalationDetailPage(): React.JSX.Element {
  const { escalationId = "" } = useParams<{ escalationId: string }>();
  const detailQuery = useEscalationDetail(escalationId);
  const result = detailQuery.data;
  const escalation = result?.supported ? result.data : undefined;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Button asChild variant="ghost" size="sm" className="-ml-2">
          <Link to="/escalations">
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>Back to Escalations</span>
          </Link>
        </Button>

        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={() => void detailQuery.refetch()}
          disabled={detailQuery.isFetching}
        >
          <RefreshCw
            className={detailQuery.isFetching ? "h-4 w-4 animate-spin" : "h-4 w-4"}
            aria-hidden="true"
          />
          <span>Refresh</span>
        </Button>
      </div>

      {detailQuery.isLoading ? (
        <div className="space-y-4">
          <Skeleton className="h-36 w-full rounded-xl" />
          <Skeleton className="h-56 w-full rounded-xl" />
        </div>
      ) : detailQuery.isError ? (
        <Card className="border-destructive/30">
          <CardContent className="flex flex-col items-start justify-between gap-3 p-6 sm:flex-row sm:items-center">
            <div className="flex items-start gap-2.5 text-sm text-destructive">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <div>
                <p className="font-medium">Unable to load escalation details</p>
                <p className="text-xs text-muted-foreground">
                  The backend returned an error while fetching escalation{" "}
                  <code className="font-mono">{escalationId}</code>.
                </p>
              </div>
            </div>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => void detailQuery.refetch()}
            >
              Retry
            </Button>
          </CardContent>
        </Card>
      ) : result && !result.supported ? (
        <Card>
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <CardTitle className="text-lg">Escalation {escalationId}</CardTitle>
              <Badge variant="secondary">Endpoint Pending</Badge>
            </div>
            <CardDescription>
              Customer context, AI summary, human assignment, and handoff workflow
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="flex items-start gap-2.5 rounded-lg border border-dashed border-border bg-muted/20 p-4 text-sm text-muted-foreground">
              <Info className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
              <span className="text-xs">
                Escalation detail inspection requires the backend endpoint{" "}
                <code className="rounded bg-muted px-1">{result.endpoint}</code>.
              </span>
            </div>
          </CardContent>
        </Card>
      ) : escalation ? (
        <>
          {/* Header & Customer Context */}
          <Card>
            <CardHeader>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <CardTitle className="text-lg">{escalation.reason}</CardTitle>
                  <CardDescription className="font-mono text-xs">
                    Escalation ID: {escalation.escalation_id}
                  </CardDescription>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <EscalationPriorityBadge priority={escalation.priority} />
                  <EscalationStatusBadge status={escalation.status} />
                </div>
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              <dl className="grid gap-4 text-sm sm:grid-cols-2 lg:grid-cols-4">
                <div>
                  <dt className="text-xs font-medium text-muted-foreground">
                    Customer Reference
                  </dt>
                  <dd className="mt-0.5 text-foreground">
                    {escalation.customer_reference || "—"}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-muted-foreground">
                    Related Order
                  </dt>
                  <dd className="mt-0.5 font-mono text-foreground">
                    {escalation.order_number || escalation.order_id || "—"}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-muted-foreground">
                    Triggering Agent
                  </dt>
                  <dd className="mt-0.5 text-foreground">
                    {escalation.triggering_agent}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-muted-foreground">
                    Support Ticket Reference
                  </dt>
                  <dd className="mt-0.5 font-mono text-foreground">
                    {escalation.support_ticket_id || "—"}
                  </dd>
                </div>
              </dl>

              {escalation.customer_issue ? (
                <div className="rounded-lg border border-border bg-muted/20 p-3 text-xs">
                  <span className="font-medium text-foreground">Customer Issue: </span>
                  <span className="text-muted-foreground">
                    {escalation.customer_issue}
                  </span>
                </div>
              ) : null}

              {/* Cross-module Navigation */}
              <div className="flex flex-wrap items-center gap-2 border-t border-border pt-3">
                {escalation.conversation_id ? (
                  <Button asChild variant="outline" size="sm">
                    <Link to={`/conversations/${escalation.conversation_id}`}>
                      View Conversation
                    </Link>
                  </Button>
                ) : null}
                {escalation.execution_ids.map((execId) => (
                  <Button key={execId} asChild variant="outline" size="sm">
                    <Link to={`/executions/${execId}`}>Execution {execId}</Link>
                  </Button>
                ))}
                {escalation.approval_ids.map((aprId) => (
                  <Button key={aprId} asChild variant="outline" size="sm">
                    <Link to={`/approvals/${aprId}`}>Approval {aprId}</Link>
                  </Button>
                ))}
              </div>
            </CardContent>
          </Card>

          <div className="grid gap-6 lg:grid-cols-2">
            {/* AI Context & Relevant Messages */}
            <div className="space-y-6">
              <Card>
                <CardHeader>
                  <div className="flex items-center gap-2">
                    <Bot className="h-4 w-4 text-accent" aria-hidden="true" />
                    <CardTitle className="text-base">AI Context</CardTitle>
                  </div>
                  <CardDescription>
                    AI-generated handoff summary (kept separate from human
                    resolution).
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div>
                    <p className="text-xs font-medium text-muted-foreground">
                      AI Summary
                    </p>
                    <p className="mt-1 text-sm text-foreground">
                      {escalation.ai_summary || "No AI summary provided."}
                    </p>
                  </div>

                  {escalation.relevant_messages.length > 0 ? (
                    <div className="space-y-2">
                      <p className="text-xs font-medium text-muted-foreground">
                        Relevant Conversation Messages
                      </p>
                      <ul className="space-y-2">
                        {escalation.relevant_messages.map((msg) => (
                          <li
                            key={msg.id}
                            className="rounded-md border border-border bg-muted/20 p-2.5 text-xs"
                          >
                            <div className="mb-1 flex justify-between text-muted-foreground">
                              <span className="font-semibold text-foreground">
                                {msg.speaker}
                              </span>
                              <time dateTime={msg.created_at}>
                                {formatDateTime(msg.created_at)}
                              </time>
                            </div>
                            <p className="text-foreground">{msg.content}</p>
                          </li>
                        ))}
                      </ul>
                    </div>
                  ) : null}
                </CardContent>
              </Card>

              <EscalationTimeline events={escalation.timeline} />
            </div>

            {/* Human Assignment, Handoff & Resolution */}
            <EscalationWorkflowPanel escalation={escalation} />
          </div>
        </>
      ) : null}
    </div>
  );
}
