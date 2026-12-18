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
import { ExecutionTraceViewer } from "@/features/executions/components/execution-trace-viewer";
import { FailureInvestigationCard } from "@/features/executions/components/failure-investigation-card";
import { JsonPayloadViewer } from "@/features/executions/components/json-payload-viewer";
import { ToolRegistryCard } from "@/features/executions/components/tool-registry-card";
import { useToolExecutionDetail } from "@/features/executions/hooks/use-executions";
import type { ToolExecutionStatus } from "@/features/executions/types/execution.types";
import { formatDurationMs } from "@/features/executions/utils/mask-sensitive-data";
import { formatDateTime } from "@/lib/utils";

function getStatusBadgeVariant(
  status: ToolExecutionStatus,
): "default" | "secondary" | "success" | "warning" | "destructive" {
  switch (status) {
    case "succeeded":
      return "success";
    case "failed":
      return "destructive";
    case "pending_approval":
      return "warning";
    case "running":
      return "default";
    case "cancelled":
    default:
      return "secondary";
  }
}

export function ExecutionDetailPage(): React.JSX.Element {
  const { executionId = "" } = useParams<{ executionId: string }>();
  const detailQuery = useToolExecutionDetail(executionId);
  const result = detailQuery.data;
  const execution = result?.supported ? result.data : undefined;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Button asChild variant="ghost" size="sm" className="-ml-2">
          <Link to="/executions">
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>Back to Tool Executions</span>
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
          <Skeleton className="h-64 w-full rounded-xl" />
        </div>
      ) : detailQuery.isError ? (
        <Card className="border-destructive/30">
          <CardContent className="flex flex-col items-start justify-between gap-3 p-6 sm:flex-row sm:items-center">
            <div className="flex items-start gap-2.5 text-sm text-destructive">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <div>
                <p className="font-medium">Unable to load execution details</p>
                <p className="text-xs text-muted-foreground">
                  The backend returned an error while fetching execution{" "}
                  <code className="font-mono">{executionId}</code>.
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
              <CardTitle className="text-lg">Execution {executionId}</CardTitle>
              <Badge variant="secondary">Endpoint Pending</Badge>
            </div>
            <CardDescription>
              Tool execution details, masked payloads, and trace timeline
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="flex items-start gap-2.5 rounded-lg border border-dashed border-border bg-muted/20 p-4 text-sm text-muted-foreground">
              <Info className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
              <span className="text-xs">
                Execution detail inspection requires the backend endpoint{" "}
                <code className="rounded bg-muted px-1">{result.endpoint}</code>.
              </span>
            </div>
          </CardContent>
        </Card>
      ) : execution ? (
        <>
          {/* Execution Summary */}
          <Card>
            <CardHeader>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <CardTitle className="font-mono text-lg">
                    {execution.tool_name}
                  </CardTitle>
                  <CardDescription className="font-mono text-xs">
                    Execution ID: {execution.execution_id}
                  </CardDescription>
                </div>
                <Badge variant={getStatusBadgeVariant(execution.status)}>
                  {execution.status}
                </Badge>
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              <dl className="grid gap-4 text-sm sm:grid-cols-2 lg:grid-cols-4">
                <div>
                  <dt className="text-xs font-medium text-muted-foreground">Agent</dt>
                  <dd className="mt-0.5 text-foreground">{execution.agent_name}</dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-muted-foreground">
                    Conversation Reference
                  </dt>
                  <dd className="mt-0.5">
                    {execution.conversation_id ? (
                      <Link
                        to={`/conversations/${execution.conversation_id}`}
                        className="font-mono text-accent hover:underline"
                      >
                        {execution.conversation_id}
                      </Link>
                    ) : (
                      <span className="text-muted-foreground">—</span>
                    )}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-muted-foreground">
                    Start Time
                  </dt>
                  <dd className="mt-0.5 text-foreground">
                    {formatDateTime(execution.started_at)}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-muted-foreground">
                    Completion Time
                  </dt>
                  <dd className="mt-0.5 text-foreground">
                    {formatDateTime(execution.completed_at)}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-muted-foreground">
                    Duration
                  </dt>
                  <dd className="mt-0.5 text-foreground">
                    {formatDurationMs(execution.duration_ms)}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-muted-foreground">
                    Initiated By
                  </dt>
                  <dd className="mt-0.5 text-foreground">
                    {execution.initiated_by || "—"}
                  </dd>
                </div>
              </dl>

              {execution.error_message ? (
                <div className="rounded-md border border-destructive/20 bg-red-50/40 p-3 text-xs text-destructive">
                  <span className="font-semibold">Error summary: </span>
                  {execution.error_message}
                </div>
              ) : null}
            </CardContent>
          </Card>

          {/* Failure Investigation (when failed or error present) */}
          {execution.status === "failed" || execution.error_message ? (
            <FailureInvestigationCard execution={execution} />
          ) : null}

          {/* Input & Output Payloads */}
          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Input Inspection</CardTitle>
                <CardDescription>
                  Structured tool invocation arguments with sensitive values masked.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <JsonPayloadViewer
                  title="Input Payload"
                  payload={execution.input_payload}
                  emptyText="No input arguments recorded."
                />
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <CardTitle className="text-base">Output Inspection</CardTitle>
                  <Badge variant={getStatusBadgeVariant(execution.status)}>
                    Result: {execution.status}
                  </Badge>
                </div>
                <CardDescription>
                  {execution.status === "succeeded"
                    ? "Confirmed tool execution output."
                    : "Tool execution has not completed successfully."}
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-3">
                <JsonPayloadViewer
                  title="Output Payload"
                  payload={execution.output_payload}
                  emptyText="No output payload recorded."
                />
                {execution.execution_metadata ? (
                  <JsonPayloadViewer
                    title="Execution Metadata"
                    payload={execution.execution_metadata}
                  />
                ) : null}
              </CardContent>
            </Card>
          </div>

          {/* Trace & Tool Registry */}
          <div className="grid gap-6 lg:grid-cols-3">
            <div className="lg:col-span-2">
              <ExecutionTraceViewer events={execution.trace_events} />
            </div>
            <div>
              <ToolRegistryCard
                toolName={execution.tool_name}
                toolDefinition={execution.tool_definition}
              />
            </div>
          </div>
        </>
      ) : null}
    </div>
  );
}
