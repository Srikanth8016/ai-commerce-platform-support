import * as React from "react";
import { Link, useParams } from "react-router-dom";
import { AlertCircle, ArrowLeft, Info, RefreshCw } from "lucide-react";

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
  AuditActorBadge,
  AuditResultBadge,
} from "@/features/audit-logs/components/audit-result-badge";
import { useAuditEventDetail } from "@/features/audit-logs/hooks/use-audit-logs";
import { JsonPayloadViewer } from "@/features/executions/components/json-payload-viewer";
import { formatDateTime } from "@/lib/utils";

export function AuditEventDetailPage(): React.JSX.Element {
  const { eventId = "" } = useParams<{ eventId: string }>();
  const detailQuery = useAuditEventDetail(eventId);
  const result = detailQuery.data;
  const event = result?.supported ? result.data : undefined;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Button asChild variant="ghost" size="sm" className="-ml-2">
          <Link to="/audit-logs">
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>Back to Audit Logs</span>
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
          <Skeleton className="h-48 w-full rounded-xl" />
        </div>
      ) : detailQuery.isError ? (
        <Card className="border-destructive/30">
          <CardContent className="flex flex-col items-start justify-between gap-3 p-6 sm:flex-row sm:items-center">
            <div className="flex items-start gap-2.5 text-sm text-destructive">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <div>
                <p className="font-medium">Unable to load audit event</p>
                <p className="text-xs text-muted-foreground">
                  The backend returned an error while fetching event{" "}
                  <code className="font-mono">{eventId}</code>.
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
              <CardTitle className="text-lg">Audit Event {eventId}</CardTitle>
              <Badge variant="secondary">Endpoint Pending</Badge>
            </div>
            <CardDescription>
              Read-only audit event metadata and correlation links
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="flex items-start gap-2.5 rounded-lg border border-dashed border-border bg-muted/20 p-4 text-sm text-muted-foreground">
              <Info className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
              <span className="text-xs">
                Audit event detail inspection requires the backend endpoint{" "}
                <code className="rounded bg-muted px-1">{result.endpoint}</code>.
              </span>
            </div>
          </CardContent>
        </Card>
      ) : event ? (
        <>
          <Card>
            <CardHeader>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <CardTitle className="font-mono text-lg">
                    {event.event_type}
                  </CardTitle>
                  <CardDescription className="font-mono text-xs">
                    Event ID: {event.event_id}
                  </CardDescription>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <AuditActorBadge actorType={event.actor_type} />
                  <AuditResultBadge result={event.result} />
                </div>
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              <dl className="grid gap-4 text-sm sm:grid-cols-2 lg:grid-cols-4">
                <div>
                  <dt className="text-xs font-medium text-muted-foreground">
                    Actor Identifier
                  </dt>
                  <dd className="mt-0.5 font-mono text-foreground">
                    {event.actor_id}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-muted-foreground">
                    Agent Name
                  </dt>
                  <dd className="mt-0.5 text-foreground">
                    {event.agent_name || "—"}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-muted-foreground">
                    Action Performed
                  </dt>
                  <dd className="mt-0.5 font-medium text-foreground">
                    {event.action}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-muted-foreground">
                    Target Resource
                  </dt>
                  <dd className="mt-0.5 font-mono text-foreground">
                    {event.target_resource || "—"}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-muted-foreground">
                    Event Timestamp
                  </dt>
                  <dd className="mt-0.5 text-foreground">
                    {formatDateTime(event.timestamp)}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-muted-foreground">
                    Correlation ID
                  </dt>
                  <dd className="mt-0.5 font-mono text-foreground">
                    {event.correlation_id || "—"}
                  </dd>
                </div>
                {event.retention_policy ? (
                  <div>
                    <dt className="text-xs font-medium text-muted-foreground">
                      Retention Policy
                    </dt>
                    <dd className="mt-0.5 text-foreground">
                      {event.retention_policy}
                    </dd>
                  </div>
                ) : null}
              </dl>

              {/* Related Activity Investigation */}
              <div className="flex flex-wrap items-center gap-2 border-t border-border pt-3">
                {event.conversation_id ? (
                  <Button asChild variant="outline" size="sm">
                    <Link to={`/conversations/${event.conversation_id}`}>
                      Related Conversation
                    </Link>
                  </Button>
                ) : null}
                {event.execution_id ? (
                  <Button asChild variant="outline" size="sm">
                    <Link to={`/executions/${event.execution_id}`}>
                      Related Execution
                    </Link>
                  </Button>
                ) : null}
                {event.approval_id ? (
                  <Button asChild variant="outline" size="sm">
                    <Link to={`/approvals/${event.approval_id}`}>
                      Related Approval
                    </Link>
                  </Button>
                ) : null}
                {event.escalation_id ? (
                  <Button asChild variant="outline" size="sm">
                    <Link to={`/escalations/${event.escalation_id}`}>
                      Related Escalation
                    </Link>
                  </Button>
                ) : null}
                {event.support_ticket_id ? (
                  <Badge variant="secondary" className="font-mono">
                    Support Ticket: {event.support_ticket_id}
                  </Badge>
                ) : null}
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Structured Event Metadata</CardTitle>
              <CardDescription>
                Read-only audit payload with sensitive fields masked.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <JsonPayloadViewer
                title="Event Metadata"
                payload={event.metadata}
                emptyText="No additional metadata recorded for this audit event."
              />
            </CardContent>
          </Card>
        </>
      ) : null}
    </div>
  );
}
