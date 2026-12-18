import * as React from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  AlertTriangle,
  ArrowUpDown,
  ChevronLeft,
  ChevronRight,
  ExternalLink,
  Info,
  RefreshCw,
  Search,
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
import {
  EscalationPriorityBadge,
  EscalationStatusBadge,
} from "@/features/escalations/components/escalation-badges";
import { EscalationKpiCards } from "@/features/escalations/components/escalation-kpi-cards";
import { useEscalationsList } from "@/features/escalations/hooks/use-escalations";
import type {
  EscalationListParams,
  EscalationPriority,
  EscalationStatus,
  EscalationSupervisorView,
} from "@/features/escalations/types/escalation.types";
import { formatDateTime } from "@/lib/utils";

const PAGE_SIZE = 10;

const SUPERVISOR_VIEWS: { id: EscalationSupervisorView; label: string }[] = [
  { id: "all", label: "All Escalations" },
  { id: "unassigned", label: "Unassigned" },
  { id: "high_priority", label: "High / Critical" },
  { id: "waiting_action", label: "Waiting for Action" },
  { id: "recently_resolved", label: "Recently Resolved" },
];

export function EscalationsPage(): React.JSX.Element {
  const [view, setView] = React.useState<EscalationSupervisorView>("all");
  const [search, setSearch] = React.useState("");
  const [statusFilter, setStatusFilter] = React.useState<EscalationStatus | "">(
    "",
  );
  const [priorityFilter, setPriorityFilter] = React.useState<
    EscalationPriority | ""
  >("");
  const [reasonFilter, setReasonFilter] = React.useState("");
  const [agentFilter, setAgentFilter] = React.useState("");
  const [assignedFilter, setAssignedFilter] = React.useState("");
  const [dateFrom, setDateFrom] = React.useState("");
  const [dateTo, setDateTo] = React.useState("");
  const [sortBy, setSortBy] = React.useState<
    "created_at" | "updated_at" | "priority"
  >("created_at");
  const [sortDir, setSortDir] = React.useState<"asc" | "desc">("desc");
  const [page, setPage] = React.useState(1);

  const queryParams: EscalationListParams = React.useMemo(
    () => ({
      page,
      page_size: PAGE_SIZE,
      view,
      search: search.trim() || undefined,
      status: statusFilter || undefined,
      priority: priorityFilter || undefined,
      reason: reasonFilter.trim() || undefined,
      triggering_agent: agentFilter.trim() || undefined,
      assigned_agent_id: assignedFilter.trim() || undefined,
      date_from: dateFrom || undefined,
      date_to: dateTo || undefined,
      sort_by: sortBy,
      sort_dir: sortDir,
    }),
    [
      page,
      view,
      search,
      statusFilter,
      priorityFilter,
      reasonFilter,
      agentFilter,
      assignedFilter,
      dateFrom,
      dateTo,
      sortBy,
      sortDir,
    ],
  );

  const escalationsQuery = useEscalationsList(queryParams);
  const result = escalationsQuery.data;
  const isSupported = result?.supported === true;
  const payload = result?.supported ? result.data : undefined;
  const items = payload?.items ?? [];
  const total = payload?.total ?? 0;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  React.useEffect(() => {
    setPage(1);
  }, [
    view,
    search,
    statusFilter,
    priorityFilter,
    reasonFilter,
    agentFilter,
    assignedFilter,
    dateFrom,
    dateTo,
  ]);

  const hasFilters = Boolean(
    search ||
      statusFilter ||
      priorityFilter ||
      reasonFilter ||
      agentFilter ||
      assignedFilter ||
      dateFrom ||
      dateTo,
  );

  const clearFilters = (): void => {
    setSearch("");
    setStatusFilter("");
    setPriorityFilter("");
    setReasonFilter("");
    setAgentFilter("");
    setAssignedFilter("");
    setDateFrom("");
    setDateTo("");
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 border-b border-border pb-6 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
            Escalation Management
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Monitor AI-to-human escalations, assign support agents, and track
            supervisor handoff resolution.
          </p>
        </div>

        <div className="flex items-center gap-2">
          {!escalationsQuery.isLoading && result && !result.supported ? (
            <Badge variant="secondary">Endpoint Pending</Badge>
          ) : null}
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => void escalationsQuery.refetch()}
            disabled={escalationsQuery.isFetching}
          >
            <RefreshCw
              className={
                escalationsQuery.isFetching ? "h-4 w-4 animate-spin" : "h-4 w-4"
              }
              aria-hidden="true"
            />
            <span>Refresh</span>
          </Button>
        </div>
      </div>

      <EscalationKpiCards
        overview={payload?.overview}
        isLoading={escalationsQuery.isLoading}
        isSupported={isSupported}
      />

      {/* Supervisor Quick Views */}
      <div
        role="tablist"
        aria-label="Supervisor escalation views"
        className="flex flex-wrap gap-2"
      >
        {SUPERVISOR_VIEWS.map((tab) => {
          const active = view === tab.id;
          return (
            <Button
              key={tab.id}
              type="button"
              role="tab"
              aria-selected={active}
              variant={active ? "default" : "outline"}
              size="sm"
              onClick={() => setView(tab.id)}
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
              <AlertTriangle className="h-4 w-4 text-accent" aria-hidden="true" />
              <CardTitle className="text-base">Escalation Queue</CardTitle>
            </div>
            {hasFilters ? (
              <Button type="button" variant="ghost" size="sm" onClick={clearFilters}>
                Clear filters
              </Button>
            ) : null}
          </div>
          <CardDescription>
            Server-paginated escalations with human assignment and handoff tracking.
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
                placeholder="Search escalation ID, conversation, or customer..."
                aria-label="Search escalations"
                className="pl-9 pr-9"
              />
              {search ? (
                <button
                  type="button"
                  onClick={() => setSearch("")}
                  aria-label="Clear escalation search"
                  className="absolute top-1/2 right-2.5 -translate-y-1/2 text-muted-foreground hover:text-foreground"
                >
                  <X className="h-4 w-4" aria-hidden="true" />
                </button>
              ) : null}
            </div>

            <select
              aria-label="Filter by escalation status"
              value={statusFilter}
              onChange={(e) =>
                setStatusFilter(e.target.value as EscalationStatus | "")
              }
              className="h-10 rounded-md border border-input bg-card px-3 text-sm text-foreground"
            >
              <option value="">All statuses</option>
              <option value="open">Open</option>
              <option value="assigned">Assigned</option>
              <option value="in_progress">In Progress</option>
              <option value="waiting_info">Waiting Info</option>
              <option value="resolved">Resolved</option>
              <option value="reopened">Reopened</option>
            </select>

            <select
              aria-label="Filter by priority"
              value={priorityFilter}
              onChange={(e) =>
                setPriorityFilter(e.target.value as EscalationPriority | "")
              }
              className="h-10 rounded-md border border-input bg-card px-3 text-sm text-foreground"
            >
              <option value="">All priorities</option>
              <option value="critical">Critical</option>
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
            </select>

            <Input
              value={agentFilter}
              onChange={(e) => setAgentFilter(e.target.value)}
              placeholder="Triggering AI agent..."
              aria-label="Filter by triggering agent"
            />

            <div className="flex items-center gap-1.5">
              <select
                aria-label="Sort escalations"
                value={sortBy}
                onChange={(e) =>
                  setSortBy(
                    e.target.value as "created_at" | "updated_at" | "priority",
                  )
                }
                className="h-10 flex-1 rounded-md border border-input bg-card px-2.5 text-sm text-foreground"
              >
                <option value="created_at">Created At</option>
                <option value="updated_at">Last Updated</option>
                <option value="priority">Priority</option>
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
              value={reasonFilter}
              onChange={(e) => setReasonFilter(e.target.value)}
              placeholder="Filter reason..."
              aria-label="Filter by escalation reason"
              className="h-8 w-44 text-xs"
            />
            <Input
              value={assignedFilter}
              onChange={(e) => setAssignedFilter(e.target.value)}
              placeholder="Assigned human ID..."
              aria-label="Filter by assigned human agent"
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

          {escalationsQuery.isLoading ? (
            <div className="space-y-2" aria-label="Loading escalations">
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
            </div>
          ) : escalationsQuery.isError ? (
            <div className="flex flex-col items-start justify-between gap-3 rounded-lg border border-destructive/30 bg-red-50/40 p-4 sm:flex-row sm:items-center">
              <div className="flex items-start gap-2.5 text-sm text-destructive">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                <div>
                  <p className="font-medium">Unable to load escalations</p>
                  <p className="text-xs text-muted-foreground">
                    The backend returned an error while fetching escalations.
                  </p>
                </div>
              </div>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => void escalationsQuery.refetch()}
              >
                Retry
              </Button>
            </div>
          ) : result && !result.supported ? (
            <div className="flex items-start gap-3 rounded-lg border border-dashed border-border bg-muted/20 p-4 text-sm text-muted-foreground">
              <Info className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
              <div className="space-y-1">
                <p className="font-medium text-foreground">
                  Escalation management endpoint is not yet exposed by the backend
                </p>
                <p className="text-xs">
                  The backend does not currently expose{" "}
                  <code className="rounded bg-muted px-1">{result.endpoint}</code>.
                  Escalations and human handoffs are never fabricated on the frontend.
                </p>
              </div>
            </div>
          ) : items.length === 0 ? (
            <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-border bg-muted/20 p-8 text-center">
              <AlertTriangle
                className="mb-2 h-8 w-8 text-muted-foreground"
                aria-hidden="true"
              />
              <p className="text-sm font-medium text-foreground">
                No matching escalations
              </p>
              <p className="mt-1 text-xs text-muted-foreground">
                {hasFilters
                  ? "Try clearing or adjusting your active escalation filters."
                  : "There are currently no escalations in this queue."}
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
                      <th className="px-4 py-3 font-medium">Escalation ID</th>
                      <th className="px-4 py-3 font-medium">Conversation</th>
                      <th className="px-4 py-3 font-medium">Triggering Agent</th>
                      <th className="px-4 py-3 font-medium">Reason</th>
                      <th className="px-4 py-3 font-medium">Priority</th>
                      <th className="px-4 py-3 font-medium">Status</th>
                      <th className="px-4 py-3 font-medium">Assigned Human</th>
                      <th className="px-4 py-3 font-medium">Updated</th>
                      <th className="px-4 py-3 text-right font-medium">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border bg-card">
                    {items.map((item) => (
                      <tr key={item.escalation_id} className="hover:bg-muted/20">
                        <td className="px-4 py-3 font-mono text-xs text-foreground">
                          {item.escalation_id}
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
                        <td className="px-4 py-3 text-xs text-foreground">
                          {item.triggering_agent}
                        </td>
                        <td className="px-4 py-3 text-xs text-muted-foreground">
                          {item.reason}
                        </td>
                        <td className="px-4 py-3">
                          <EscalationPriorityBadge priority={item.priority} />
                        </td>
                        <td className="px-4 py-3">
                          <EscalationStatusBadge status={item.status} />
                        </td>
                        <td className="px-4 py-3 text-xs text-foreground">
                          {item.assigned_agent_name || "Unassigned"}
                        </td>
                        <td className="px-4 py-3 text-xs text-muted-foreground">
                          {formatDateTime(item.updated_at)}
                        </td>
                        <td className="px-4 py-3 text-right">
                          <Button asChild variant="outline" size="sm">
                            <Link to={`/escalations/${item.escalation_id}`}>
                              <span>Manage</span>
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
