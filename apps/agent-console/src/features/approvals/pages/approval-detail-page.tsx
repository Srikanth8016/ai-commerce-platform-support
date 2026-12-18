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
  ApprovalPriorityBadge,
  ApprovalStatusBadge,
} from "@/features/approvals/components/approval-badges";
import { ApprovalDecisionPanel } from "@/features/approvals/components/approval-decision-panel";
import { useApprovalDetail } from "@/features/approvals/hooks/use-approvals";
import { JsonPayloadViewer } from "@/features/executions/components/json-payload-viewer";
import { formatDateTime } from "@/lib/utils";

export function ApprovalDetailPage(): React.JSX.Element {
  const { approvalId = "" } = useParams<{ approvalId: string }>();
  const detailQuery = useApprovalDetail(approvalId);
  const result = detailQuery.data;
  const approval = result?.supported ? result.data : undefined;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Button asChild variant="ghost" size="sm" className="-ml-2">
          <Link to="/approvals">
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>Back to Approval Queue</span>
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
                <p className="font-medium">Unable to load approval request</p>
                <p className="text-xs text-muted-foreground">
                  The backend returned an error while fetching request{" "}
                  <code className="font-mono">{approvalId}</code>.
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
              <CardTitle className="text-lg">Approval Request {approvalId}</CardTitle>
              <Badge variant="secondary">Endpoint Pending</Badge>
            </div>
            <CardDescription>
              Human-in-the-loop request details, evidence, and decision controls
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="flex items-start gap-2.5 rounded-lg border border-dashed border-border bg-muted/20 p-4 text-sm text-muted-foreground">
              <Info className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
              <span className="text-xs">
                Approval detail inspection requires the backend endpoint{" "}
                <code className="rounded bg-muted px-1">{result.endpoint}</code>.
              </span>
            </div>
          </CardContent>
        </Card>
      ) : approval ? (
        <>
          {/* Request Information */}
          <Card>
            <CardHeader>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <CardTitle className="text-lg">{approval.action_label}</CardTitle>
                  <CardDescription className="font-mono text-xs">
                    Request ID: {approval.approval_id}
                  </CardDescription>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <ApprovalPriorityBadge priority={approval.priority} />
                  <ApprovalStatusBadge status={approval.status} />
                </div>
              </div>
            </CardHeader>
            <CardContent>
              <dl className="grid gap-4 text-sm sm:grid-cols-2 lg:grid-cols-4">
                <div>
                  <dt className="text-xs font-medium text-muted-foreground">
                    Requesting Agent
                  </dt>
                  <dd className="mt-0.5 text-foreground">{approval.agent_name}</dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-muted-foreground">
                    Conversation Reference
                  </dt>
                  <dd className="mt-0.5">
                    {approval.conversation_id ? (
                      <Link
                        to={`/conversations/${approval.conversation_id}`}
                        className="font-mono text-accent hover:underline"
                      >
                        {approval.conversation_id}
                      </Link>
                    ) : (
                      <span className="text-muted-foreground">—</span>
                    )}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-muted-foreground">
                    Customer Reference
                  </dt>
                  <dd className="mt-0.5 text-foreground">
                    {approval.customer_reference || "—"}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-muted-foreground">
                    Related Order
                  </dt>
                  <dd className="mt-0.5 font-mono text-foreground">
                    {approval.order_number || approval.order_id || "—"}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-muted-foreground">
                    Requested Timestamp
                  </dt>
                  <dd className="mt-0.5 text-foreground">
                    {formatDateTime(approval.requested_at)}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-muted-foreground">
                    Expiration Timestamp
                  </dt>
                  <dd className="mt-0.5 text-foreground">
                    {formatDateTime(approval.expires_at)}
                  </dd>
                </div>
                {approval.requested_amount !== null ? (
                  <div>
                    <dt className="text-xs font-medium text-muted-foreground">
                      Requested Amount
                    </dt>
                    <dd className="mt-0.5 font-semibold text-foreground">
                      {approval.currency ? `${approval.currency} ` : ""}
                      {approval.requested_amount.toFixed(2)}
                    </dd>
                  </div>
                ) : null}
              </dl>
            </CardContent>
          </Card>

          <div className="grid gap-6 lg:grid-cols-2">
            {/* Business Context & Supporting Evidence */}
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Business Context & Evidence</CardTitle>
                <CardDescription>
                  Agent justification, customer context, and backend evidence.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div>
                  <p className="text-xs font-medium text-muted-foreground">
                    Agent Justification
                  </p>
                  <p className="mt-1 text-sm text-foreground">{approval.reason}</p>
                </div>
                {approval.customer_context ? (
                  <div>
                    <p className="text-xs font-medium text-muted-foreground">
                      Customer Context
                    </p>
                    <p className="mt-1 text-sm text-foreground">
                      {approval.customer_context}
                    </p>
                  </div>
                ) : null}
                {approval.policy_notes ? (
                  <div>
                    <p className="text-xs font-medium text-muted-foreground">
                      Applicable Policy
                    </p>
                    <p className="mt-1 text-xs text-muted-foreground">
                      {approval.policy_notes}
                    </p>
                  </div>
                ) : null}
                {approval.order_summary ? (
                  <JsonPayloadViewer
                    title="Order Context"
                    payload={approval.order_summary}
                  />
                ) : null}
                {approval.supporting_evidence ? (
                  <JsonPayloadViewer
                    title="Supporting Evidence"
                    payload={approval.supporting_evidence}
                  />
                ) : null}
              </CardContent>
            </Card>

            {/* Proposed Action vs Execution Status */}
            <div className="space-y-6">
              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Proposed Action</CardTitle>
                  <CardDescription>
                    Requested operation (not yet executed until approved and
                    dispatched).
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-4">
                  <dl className="grid gap-3 text-sm sm:grid-cols-2">
                    <div>
                      <dt className="text-xs font-medium text-muted-foreground">
                        Action Type
                      </dt>
                      <dd className="mt-0.5 font-mono text-foreground">
                        {approval.action_type}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-xs font-medium text-muted-foreground">
                        Target Resource
                      </dt>
                      <dd className="mt-0.5 font-mono text-foreground">
                        {approval.target_resource || "—"}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-xs font-medium text-muted-foreground">
                        Requested Tool
                      </dt>
                      <dd className="mt-0.5 font-mono text-foreground">
                        {approval.requested_tool || "—"}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-xs font-medium text-muted-foreground">
                        Financial Impact
                      </dt>
                      <dd className="mt-0.5 text-foreground">
                        {approval.financial_impact || "—"}
                      </dd>
                    </div>
                  </dl>

                  {approval.proposed_changes ? (
                    <JsonPayloadViewer
                      title="Proposed Changes"
                      payload={approval.proposed_changes}
                    />
                  ) : null}

                  <div className="rounded-lg border border-border bg-muted/20 p-3 text-xs">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-medium text-foreground">
                        Execution Status:{" "}
                        <Badge variant="secondary">
                          {approval.execution_status || "Not Executed"}
                        </Badge>
                      </span>
                      {approval.execution_id ? (
                        <Link
                          to={`/executions/${approval.execution_id}`}
                          className="font-mono text-accent hover:underline"
                        >
                          View Execution {approval.execution_id}
                        </Link>
                      ) : null}
                    </div>
                  </div>
                </CardContent>
              </Card>

              <ApprovalDecisionPanel approval={approval} />
            </div>
          </div>
        </>
      ) : null}
    </div>
  );
}
