import * as React from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  ArrowUpDown,
  ChevronLeft,
  ChevronRight,
  Download,
  ExternalLink,
  FileText,
  Info,
  RefreshCw,
  Search,
  X,
} from "lucide-react";
import { toast } from "sonner";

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
import { AuditKpiCards } from "@/features/audit-logs/components/audit-kpi-cards";
import {
  AuditActorBadge,
  AuditResultBadge,
} from "@/features/audit-logs/components/audit-result-badge";
import { useAuditLogs } from "@/features/audit-logs/hooks/use-audit-logs";
import type {
  AuditActorType,
  AuditGovernanceView,
  AuditListParams,
  AuditResultStatus,
} from "@/features/audit-logs/types/audit.types";
import { downloadAuditLogsCsv } from "@/features/audit-logs/utils/export-audit-csv";
import { formatDateTime } from "@/lib/utils";

const PAGE_SIZE = 10;

const GOVERNANCE_VIEWS: { id: AuditGovernanceView; label: string }[] = [
  { id: "all", label: "All Events" },
  { id: "agent_actions", label: "Agent Actions" },
  { id: "approval_required", label: "Approval Required" },
  { id: "denied", label: "Denied by Auth" },
  { id: "failed_tools", label: "Failed Tools" },
  { id: "approval_decisions", label: "Approval Decisions" },
  { id: "human_overrides", label: "Human Overrides" },
  { id: "escalations", label: "Escalations" },
];

export function AuditLogsPage(): React.JSX.Element {
  const [governanceView, setGovernanceView] =
    React.useState<AuditGovernanceView>("all");
  const [search, setSearch] = React.useState("");
  const [eventType, setEventType] = React.useState("");
  const [actorType, setActorType] = React.useState<AuditActorType | "">("");
  const [agentName, setAgentName] = React.useState("");
  const [actionFilter, setActionFilter] = React.useState("");
  const [resultFilter, setResultFilter] = React.useState<AuditResultStatus | "">(
    "",
  );
  const [correlationId, setCorrelationId] = React.useState("");
  const [dateFrom, setDateFrom] = React.useState("");
  const [dateTo, setDateTo] = React.useState("");
  const [sortBy, setSortBy] = React.useState<
    "timestamp" | "event_type" | "result"
  >("timestamp");
  const [sortDir, setSortDir] = React.useState<"asc" | "desc">("desc");
  const [page, setPage] = React.useState(1);

  const queryParams: AuditListParams = React.useMemo(
    () => ({
      page,
      page_size: PAGE_SIZE,
      governance_view: governanceView,
      search: search.trim() || undefined,
      event_type: eventType.trim() || undefined,
      actor_type: actorType || undefined,
      agent_name: agentName.trim() || undefined,
      action: actionFilter.trim() || undefined,
      result: resultFilter || undefined,
      correlation_id: correlationId.trim() || undefined,
      date_from: dateFrom || undefined,
      date_to: dateTo || undefined,
      sort_by: sortBy,
      sort_dir: sortDir,
    }),
    [
      page,
      governanceView,
      search,
      eventType,
      actorType,
      agentName,
      actionFilter,
      resultFilter,
      correlationId,
      dateFrom,
      dateTo,
      sortBy,
      sortDir,
    ],
  );

  const auditQuery = useAuditLogs(queryParams);
  const result = auditQuery.data;
  const isSupported = result?.supported === true;
  const payload = result?.supported ? result.data : undefined;
  const items = payload?.items ?? [];
  const total = payload?.total ?? 0;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  React.useEffect(() => {
    setPage(1);
  }, [
    governanceView,
    search,
    eventType,
    actorType,
    agentName,
    actionFilter,
    resultFilter,
    correlationId,
    dateFrom,
    dateTo,
  ]);

  const hasFilters = Boolean(
    search ||
      eventType ||
      actorType ||
      agentName ||
      actionFilter ||
      resultFilter ||
      correlationId ||
      dateFrom ||
      dateTo,
  );

  const clearFilters = (): void => {
    setSearch("");
    setEventType("");
    setActorType("");
    setAgentName("");
    setActionFilter("");
    setResultFilter("");
    setCorrelationId("");
    setDateFrom("");
    setDateTo("");
  };

  const handleExportCsv = (): void => {
    if (items.length === 0) return;
    downloadAuditLogsCsv(items);
    toast.info(
      `Exported ${items.length} loaded audit record(s) from the current page (sensitive fields masked).`,
    );
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 border-b border-border pb-6 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
            Audit Logs &amp; Governance
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Immutable read-only audit trail for AI agent actions, tool executions,
            approval decisions, and security events.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {!auditQuery.isLoading && result && !result.supported ? (
            <Badge variant="secondary">Endpoint Pending</Badge>
          ) : null}
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={items.length === 0}
            onClick={handleExportCsv}
          >
            <Download className="h-4 w-4" aria-hidden="true" />
            <span>Export Current Page (CSV)</span>
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => void auditQuery.refetch()}
            disabled={auditQuery.isFetching}
          >
            <RefreshCw
              className={auditQuery.isFetching ? "h-4 w-4 animate-spin" : "h-4 w-4"}
              aria-hidden="true"
            />
            <span>Refresh</span>
          </Button>
        </div>
      </div>

      <AuditKpiCards
        overview={payload?.overview}
        isLoading={auditQuery.isLoading}
        isSupported={isSupported}
      />

      {/* Governance Monitoring Views */}
      <div
        role="tablist"
        aria-label="Governance monitoring views"
        className="flex flex-wrap gap-2"
      >
        {GOVERNANCE_VIEWS.map((tab) => {
          const active = governanceView === tab.id;
          return (
            <Button
              key={tab.id}
              type="button"
              role="tab"
              aria-selected={active}
              variant={active ? "default" : "outline"}
              size="sm"
              onClick={() => setGovernanceView(tab.id)}
            >
              {tab.label}
            </Button>
          );
        })}
      </div>

      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <FileText className="h-4 w-4 text-accent" aria-hidden="true" />
              <CardTitle className="text-base">Audit Log Explorer</CardTitle>
            </div>
            {hasFilters ? (
              <Button type="button" variant="ghost" size="sm" onClick={clearFilters}>
                Clear filters
              </Button>
            ) : null}
          </div>
          <CardDescription>
            Read-only audit stream. Filtering or exporting never modifies or deletes
            historical records.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-6">
            <div className="relative lg:col-span-2">
              <Search
                className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-muted-foreground"
                aria-hidden="true"
              />
              <Input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search event ID, actor, or resource..."
                aria-label="Search audit logs"
                className="pl-9 pr-9"
              />
              {search ? (
                <button
                  type="button"
                  onClick={() => setSearch("")}
                  aria-label="Clear audit search"
                  className="absolute top-1/2 right-2.5 -translate-y-1/2 text-muted-foreground hover:text-foreground"
                >
                  <X className="h-4 w-4" aria-hidden="true" />
                </button>
              ) : null}
            </div>

            <select
              aria-label="Filter by actor type"
              value={actorType}
              onChange={(e) =>
                setActorType(e.target.value as AuditActorType | "")
              }
              className="h-10 rounded-md border border-input bg-card px-3 text-sm text-foreground"
            >
              <option value="">All actor types</option>
              <option value="agent">AI Agent</option>
              <option value="human">Human</option>
              <option value="system">System</option>
            </select>

            <select
              aria-label="Filter by result"
              value={resultFilter}
              onChange={(e) =>
                setResultFilter(e.target.value as AuditResultStatus | "")
              }
              className="h-10 rounded-md border border-input bg-card px-3 text-sm text-foreground"
            >
              <option value="">All results</option>
              <option value="requested">Requested</option>
              <option value="approved">Approved (Not Executed)</option>
              <option value="executed">Executed</option>
              <option value="failed">Failed</option>
              <option value="rejected">Rejected</option>
              <option value="denied">Denied</option>
            </select>

            <Input
              value={agentName}
              onChange={(e) => setAgentName(e.target.value)}
              placeholder="Filter agent..."
              aria-label="Filter by agent"
            />

            <div className="flex items-center gap-1.5">
              <select
                aria-label="Sort audit logs"
                value={sortBy}
                onChange={(e) =>
                  setSortBy(
                    e.target.value as "timestamp" | "event_type" | "result",
                  )
                }
                className="h-10 flex-1 rounded-md border border-input bg-card px-2.5 text-sm text-foreground"
              >
                <option value="timestamp">Timestamp</option>
                <option value="event_type">Event Type</option>
                <option value="result">Result</option>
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
              value={eventType}
              onChange={(e) => setEventType(e.target.value)}
              placeholder="Event type..."
              aria-label="Filter by event type"
              className="h-8 w-40 text-xs"
            />
            <Input
              value={actionFilter}
              onChange={(e) => setActionFilter(e.target.value)}
              placeholder="Action..."
              aria-label="Filter by action"
              className="h-8 w-40 text-xs"
            />
            <Input
              value={correlationId}
              onChange={(e) => setCorrelationId(e.target.value)}
              placeholder="Correlation ID..."
              aria-label="Filter by correlation ID"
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
          </div>

          {auditQuery.isLoading ? (
            <div className="space-y-2" aria-label="Loading audit logs">
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
            </div>
          ) : auditQuery.isError ? (
            <div className="flex flex-col items-start justify-between gap-3 rounded-lg border border-destructive/30 bg-red-50/40 p-4 sm:flex-row sm:items-center">
              <div className="flex items-start gap-2.5 text-sm text-destructive">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                <div>
                  <p className="font-medium">Unable to load audit logs</p>
                  <p className="text-xs text-muted-foreground">
                    The backend returned an error while fetching audit events.
                  </p>
                </div>
              </div>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => void auditQuery.refetch()}
              >
                Retry
              </Button>
            </div>
          ) : result && !result.supported ? (
            <div className="flex items-start gap-3 rounded-lg border border-dashed border-border bg-muted/20 p-4 text-sm text-muted-foreground">
              <Info className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
              <div className="space-y-1">
                <p className="font-medium text-foreground">
                  Audit log endpoint is not yet exposed by the backend
                </p>
                <p className="text-xs">
                  The backend does not currently expose{" "}
                  <code className="rounded bg-muted px-1">{result.endpoint}</code>.
                  Audit records are never fabricated on the frontend.
                </p>
              </div>
            </div>
          ) : items.length === 0 ? (
            <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-border bg-muted/20 p-8 text-center">
              <FileText
                className="mb-2 h-8 w-8 text-muted-foreground"
                aria-hidden="true"
              />
              <p className="text-sm font-medium text-foreground">
                No matching audit events
              </p>
              <p className="mt-1 text-xs text-muted-foreground">
                {hasFilters
                  ? "Try clearing or adjusting your active audit filters."
                  : "No audit events have been recorded yet."}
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
                      <th className="px-4 py-3 font-medium">Event ID</th>
                      <th className="px-4 py-3 font-medium">Event Type</th>
                      <th className="px-4 py-3 font-medium">Actor</th>
                      <th className="px-4 py-3 font-medium">Action / Resource</th>
                      <th className="px-4 py-3 font-medium">Result</th>
                      <th className="px-4 py-3 font-medium">Timestamp</th>
                      <th className="px-4 py-3 font-medium">Correlation</th>
                      <th className="px-4 py-3 text-right font-medium">Inspect</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border bg-card">
                    {items.map((item) => (
                      <tr key={item.event_id} className="hover:bg-muted/20">
                        <td className="px-4 py-3 font-mono text-xs text-foreground">
                          {item.event_id}
                        </td>
                        <td className="px-4 py-3 font-mono text-xs text-foreground">
                          {item.event_type}
                        </td>
                        <td className="px-4 py-3 text-xs">
                          <div className="flex items-center gap-1.5">
                            <AuditActorBadge actorType={item.actor_type} />
                            <span className="text-foreground">
                              {item.agent_name || item.actor_id}
                            </span>
                          </div>
                        </td>
                        <td className="px-4 py-3 text-xs">
                          <div className="font-medium text-foreground">
                            {item.action}
                          </div>
                          {item.target_resource ? (
                            <div className="font-mono text-muted-foreground">
                              {item.target_resource}
                            </div>
                          ) : null}
                        </td>
                        <td className="px-4 py-3">
                          <AuditResultBadge result={item.result} />
                        </td>
                        <td className="px-4 py-3 text-xs text-muted-foreground">
                          {formatDateTime(item.timestamp)}
                        </td>
                        <td className="px-4 py-3 font-mono text-xs text-muted-foreground">
                          {item.correlation_id || "—"}
                        </td>
                        <td className="px-4 py-3 text-right">
                          <Button asChild variant="outline" size="sm">
                            <Link to={`/audit-logs/${item.event_id}`}>
                              <span>Details</span>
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
                  {Math.min(page * PAGE_SIZE, total)} of {total} (Export scope:
                  current page only)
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
