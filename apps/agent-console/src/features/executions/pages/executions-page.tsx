import * as React from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  ArrowUpDown,
  ChevronLeft,
  ChevronRight,
  ExternalLink,
  Info,
  RefreshCw,
  Search,
  Wrench,
  X,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { ExecutionKpiCards } from "@/features/executions/components/execution-kpi-cards";
import { useToolExecutions } from "@/features/executions/hooks/use-executions";
import type {
  ToolExecutionListParams,
  ToolExecutionStatus,
} from "@/features/executions/types/execution.types";
import { formatDurationMs } from "@/features/executions/utils/mask-sensitive-data";
import { formatDateTime } from "@/lib/utils";

const PAGE_SIZE = 10;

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

export function ExecutionsPage(): React.JSX.Element {
  const [search, setSearch] = React.useState("");
  const [toolFilter, setToolFilter] = React.useState("");
  const [agentFilter, setAgentFilter] = React.useState("");
  const [statusFilter, setStatusFilter] = React.useState<ToolExecutionStatus | "">(
    "",
  );
  const [conversationFilter, setConversationFilter] = React.useState("");
  const [failureOnly, setFailureOnly] = React.useState(false);
  const [dateFrom, setDateFrom] = React.useState("");
  const [dateTo, setDateTo] = React.useState("");
  const [sortBy, setSortBy] = React.useState<
    "started_at" | "duration_ms" | "tool_name"
  >("started_at");
  const [sortDir, setSortDir] = React.useState<"asc" | "desc">("desc");
  const [page, setPage] = React.useState(1);

  const queryParams: ToolExecutionListParams = React.useMemo(
    () => ({
      page,
      page_size: PAGE_SIZE,
      search: search.trim() || undefined,
      tool_name: toolFilter.trim() || undefined,
      agent_name: agentFilter.trim() || undefined,
      status: statusFilter || undefined,
      conversation_id: conversationFilter.trim() || undefined,
      failure_only: failureOnly || undefined,
      date_from: dateFrom || undefined,
      date_to: dateTo || undefined,
      sort_by: sortBy,
      sort_dir: sortDir,
    }),
    [
      page,
      search,
      toolFilter,
      agentFilter,
      statusFilter,
      conversationFilter,
      failureOnly,
      dateFrom,
      dateTo,
      sortBy,
      sortDir,
    ],
  );

  const executionsQuery = useToolExecutions(queryParams);
  const result = executionsQuery.data;
  const isSupported = result?.supported === true;
  const payload = result?.supported ? result.data : undefined;
  const items = payload?.items ?? [];
  const total = payload?.total ?? 0;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  React.useEffect(() => {
    setPage(1);
  }, [
    search,
    toolFilter,
    agentFilter,
    statusFilter,
    conversationFilter,
    failureOnly,
    dateFrom,
    dateTo,
  ]);

  const hasFilters = Boolean(
    search ||
      toolFilter ||
      agentFilter ||
      statusFilter ||
      conversationFilter ||
      failureOnly ||
      dateFrom ||
      dateTo,
  );

  const clearFilters = (): void => {
    setSearch("");
    setToolFilter("");
    setAgentFilter("");
    setStatusFilter("");
    setConversationFilter("");
    setFailureOnly(false);
    setDateFrom("");
    setDateTo("");
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 border-b border-border pb-6 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
            Tool Executions
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Audit tool invocation requests, execution durations, failure diagnostics,
            and trace timelines.
          </p>
        </div>

        <div className="flex items-center gap-2">
          {!executionsQuery.isLoading && result && !result.supported ? (
            <Badge variant="secondary">Endpoint Pending</Badge>
          ) : null}
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => void executionsQuery.refetch()}
            disabled={executionsQuery.isFetching}
          >
            <RefreshCw
              className={
                executionsQuery.isFetching ? "h-4 w-4 animate-spin" : "h-4 w-4"
              }
              aria-hidden="true"
            />
            <span>Refresh</span>
          </Button>
        </div>
      </div>

      <ExecutionKpiCards
        overview={payload?.overview}
        isLoading={executionsQuery.isLoading}
        isSupported={isSupported}
      />

      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Wrench className="h-4 w-4 text-accent" aria-hidden="true" />
              <CardTitle className="text-base">Execution Logs</CardTitle>
            </div>
            {hasFilters ? (
              <Button type="button" variant="ghost" size="sm" onClick={clearFilters}>
                Clear filters
              </Button>
            ) : null}
          </div>
          <CardDescription>
            Server-paginated tool execution records with sensitive-payload masking.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {/* Filters */}
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-6">
            <div className="relative lg:col-span-2">
              <Search
                className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-muted-foreground"
                aria-hidden="true"
              />
              <Input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search execution ID, tool, or conversation..."
                aria-label="Search tool executions"
                className="pl-9 pr-9"
              />
              {search ? (
                <button
                  type="button"
                  onClick={() => setSearch("")}
                  aria-label="Clear execution search"
                  className="absolute top-1/2 right-2.5 -translate-y-1/2 text-muted-foreground hover:text-foreground"
                >
                  <X className="h-4 w-4" aria-hidden="true" />
                </button>
              ) : null}
            </div>

            <Input
              value={toolFilter}
              onChange={(e) => setToolFilter(e.target.value)}
              placeholder="Filter tool name..."
              aria-label="Filter by tool name"
            />

            <Input
              value={agentFilter}
              onChange={(e) => setAgentFilter(e.target.value)}
              placeholder="Filter agent..."
              aria-label="Filter by agent"
            />

            <select
              aria-label="Filter by execution status"
              value={statusFilter}
              onChange={(e) =>
                setStatusFilter(e.target.value as ToolExecutionStatus | "")
              }
              className="h-10 rounded-md border border-input bg-card px-3 text-sm text-foreground"
            >
              <option value="">All statuses</option>
              <option value="succeeded">Succeeded</option>
              <option value="failed">Failed</option>
              <option value="running">Running</option>
              <option value="pending_approval">Pending Approval</option>
              <option value="cancelled">Cancelled</option>
            </select>

            <div className="flex items-center gap-1.5">
              <select
                aria-label="Sort tool executions"
                value={sortBy}
                onChange={(e) =>
                  setSortBy(
                    e.target.value as "started_at" | "duration_ms" | "tool_name",
                  )
                }
                className="h-10 flex-1 rounded-md border border-input bg-card px-2.5 text-sm text-foreground"
              >
                <option value="started_at">Started Time</option>
                <option value="duration_ms">Duration</option>
                <option value="tool_name">Tool Name</option>
              </select>
              <Button
                type="button"
                variant="outline"
                size="icon"
                aria-label={`Toggle sort direction (${sortDir})`}
                onClick={() =>
                  setSortDir((prev) => (prev === "asc" ? "desc" : "asc"))
                }
              >
                <ArrowUpDown className="h-4 w-4" aria-hidden="true" />
              </Button>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3 text-xs text-muted-foreground">
            <Input
              value={conversationFilter}
              onChange={(e) => setConversationFilter(e.target.value)}
              placeholder="Conversation ID..."
              aria-label="Filter by conversation ID"
              className="h-8 w-44 text-xs"
            />
            <label className="flex items-center gap-2">
              <span>From:</span>
              <Input
                type="date"
                aria-label="Filter from date"
                value={dateFrom}
                onChange={(e) => setDateFrom(e.target.value)}
                className="h-8 w-auto text-xs"
              />
            </label>
            <label className="flex items-center gap-2">
              <span>To:</span>
              <Input
                type="date"
                aria-label="Filter to date"
                value={dateTo}
                onChange={(e) => setDateTo(e.target.value)}
                className="h-8 w-auto text-xs"
              />
            </label>
            <label className="inline-flex cursor-pointer items-center gap-1.5 text-foreground">
              <input
                type="checkbox"
                checked={failureOnly}
                onChange={(e) => setFailureOnly(e.target.checked)}
                className="h-4 w-4 rounded border-input"
              />
              <span>Failures only</span>
            </label>
          </div>

          {/* States */}
          {executionsQuery.isLoading ? (
            <div className="space-y-2" aria-label="Loading tool executions">
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
            </div>
          ) : executionsQuery.isError ? (
            <div className="flex flex-col items-start justify-between gap-3 rounded-lg border border-destructive/30 bg-red-50/40 p-4 sm:flex-row sm:items-center">
              <div className="flex items-start gap-2.5 text-sm text-destructive">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                <div>
                  <p className="font-medium">Unable to load tool executions</p>
                  <p className="text-xs text-muted-foreground">
                    The backend returned an error while fetching execution logs.
                  </p>
                </div>
              </div>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => void executionsQuery.refetch()}
              >
                Retry
              </Button>
            </div>
          ) : result && !result.supported ? (
            <div className="flex items-start gap-3 rounded-lg border border-dashed border-border bg-muted/20 p-4 text-sm text-muted-foreground">
              <Info className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
              <div className="space-y-1">
                <p className="font-medium text-foreground">
                  Tool execution monitoring endpoint is not yet exposed by the backend
                </p>
                <p className="text-xs">
                  The backend does not currently expose{" "}
                  <code className="rounded bg-muted px-1">{result.endpoint}</code> or
                  LangGraph tool invocation logs. Execution records are never
                  fabricated on the frontend.
                </p>
              </div>
            </div>
          ) : items.length === 0 ? (
            <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-border bg-muted/20 p-8 text-center">
              <Wrench
                className="mb-2 h-8 w-8 text-muted-foreground"
                aria-hidden="true"
              />
              <p className="text-sm font-medium text-foreground">
                No matching tool executions
              </p>
              <p className="mt-1 text-xs text-muted-foreground">
                {hasFilters
                  ? "Try clearing or adjusting your active execution filters."
                  : "No tool invocations have been recorded yet."}
              </p>
              {hasFilters ? (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="mt-3"
                  onClick={clearFilters}
                >
                  Clear filters
                </Button>
              ) : null}
            </div>
          ) : (
            <>
              <div className="overflow-x-auto rounded-lg border border-border">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-border bg-muted/40 text-xs uppercase text-muted-foreground">
                    <tr>
                      <th className="px-4 py-3 font-medium">Execution ID</th>
                      <th className="px-4 py-3 font-medium">Tool</th>
                      <th className="px-4 py-3 font-medium">Agent</th>
                      <th className="px-4 py-3 font-medium">Conversation</th>
                      <th className="px-4 py-3 font-medium">Status</th>
                      <th className="px-4 py-3 font-medium">Started</th>
                      <th className="px-4 py-3 font-medium">Duration</th>
                      <th className="px-4 py-3 font-medium">Initiated By</th>
                      <th className="px-4 py-3 text-right font-medium">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border bg-card">
                    {items.map((item) => (
                      <tr key={item.execution_id} className="hover:bg-muted/20">
                        <td className="px-4 py-3 font-mono text-xs text-foreground">
                          {item.execution_id}
                        </td>
                        <td className="px-4 py-3 font-mono text-xs font-medium text-foreground">
                          {item.tool_name}
                        </td>
                        <td className="px-4 py-3 text-xs text-foreground">
                          {item.agent_name}
                        </td>
                        <td className="px-4 py-3 text-xs">
                          {item.conversation_id ? (
                            <Link
                              to={`/conversations/${item.conversation_id}`}
                              className="font-mono text-accent hover:underline"
                            >
                              {item.conversation_id}
                            </Link>
                          ) : (
                            <span className="text-muted-foreground">—</span>
                          )}
                        </td>
                        <td className="px-4 py-3">
                          <Badge variant={getStatusBadgeVariant(item.status)}>
                            {item.status}
                          </Badge>
                        </td>
                        <td className="px-4 py-3 text-xs text-muted-foreground">
                          {formatDateTime(item.started_at)}
                        </td>
                        <td className="px-4 py-3 text-xs text-foreground">
                          {formatDurationMs(item.duration_ms)}
                        </td>
                        <td className="px-4 py-3 text-xs text-muted-foreground">
                          {item.initiated_by || "—"}
                        </td>
                        <td className="px-4 py-3 text-right">
                          <Button asChild variant="outline" size="sm">
                            <Link to={`/executions/${item.execution_id}`}>
                              <span>Inspect</span>
                              <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                            </Link>
                          </Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
                <span>
                  Showing {(page - 1) * PAGE_SIZE + 1}–
                  {Math.min(page * PAGE_SIZE, total)} of {total}
                </span>
                <div className="flex items-center gap-2">
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={page <= 1}
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                  >
                    <ChevronLeft className="h-4 w-4" aria-hidden="true" />
                    <span>Previous</span>
                  </Button>
                  <span>
                    Page {page} of {totalPages}
                  </span>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={page >= totalPages}
                    onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                  >
                    <span>Next</span>
                    <ChevronRight className="h-4 w-4" aria-hidden="true" />
                  </Button>
                </div>
              </div>
            </>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
