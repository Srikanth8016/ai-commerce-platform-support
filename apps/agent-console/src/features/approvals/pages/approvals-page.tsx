import * as React from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  ArrowUpDown,
  CheckSquare,
  ChevronLeft,
  ChevronRight,
  ExternalLink,
  History,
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
  ApprovalPriorityBadge,
  ApprovalStatusBadge,
} from "@/features/approvals/components/approval-badges";
import { ApprovalKpiCards } from "@/features/approvals/components/approval-kpi-cards";
import { useApprovalsList } from "@/features/approvals/hooks/use-approvals";
import type {
  ApprovalListParams,
  ApprovalPriority,
  ApprovalStatus,
} from "@/features/approvals/types/approval.types";
import { formatDateTime } from "@/lib/utils";

const PAGE_SIZE = 10;

function formatAmount(amount: number | null, currency: string | null): string {
  if (amount === null || amount === undefined) return "—";
  return currency ? `${currency} ${amount.toFixed(2)}` : amount.toFixed(2);
}

export function ApprovalsPage(): React.JSX.Element {
  const [search, setSearch] = React.useState("");
  const [statusFilter, setStatusFilter] = React.useState<ApprovalStatus | "">("");
  const [actionFilter, setActionFilter] = React.useState("");
  const [agentFilter, setAgentFilter] = React.useState("");
  const [priorityFilter, setPriorityFilter] = React.useState<ApprovalPriority | "">(
    "",
  );
  const [dateFrom, setDateFrom] = React.useState("");
  const [dateTo, setDateTo] = React.useState("");
  const [sortBy, setSortBy] = React.useState<
    "requested_at" | "expires_at" | "priority"
  >("requested_at");
  const [sortDir, setSortDir] = React.useState<"asc" | "desc">("desc");
  const [page, setPage] = React.useState(1);

  const queryParams: ApprovalListParams = React.useMemo(
    () => ({
      page,
      page_size: PAGE_SIZE,
      search: search.trim() || undefined,
      status: statusFilter || undefined,
      action_type: actionFilter || undefined,
      agent_name: agentFilter.trim() || undefined,
      priority: priorityFilter || undefined,
      date_from: dateFrom || undefined,
      date_to: dateTo || undefined,
      sort_by: sortBy,
      sort_dir: sortDir,
    }),
    [
      page,
      search,
      statusFilter,
      actionFilter,
      agentFilter,
      priorityFilter,
      dateFrom,
      dateTo,
      sortBy,
      sortDir,
    ],
  );

  const approvalsQuery = useApprovalsList(queryParams);
  const result = approvalsQuery.data;
  const isSupported = result?.supported === true;
  const payload = result?.supported ? result.data : undefined;
  const items = payload?.items ?? [];
  const total = payload?.total ?? 0;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  React.useEffect(() => {
    setPage(1);
  }, [
    search,
    statusFilter,
    actionFilter,
    agentFilter,
    priorityFilter,
    dateFrom,
    dateTo,
  ]);

  const hasFilters = Boolean(
    search ||
      statusFilter ||
      actionFilter ||
      agentFilter ||
      priorityFilter ||
      dateFrom ||
      dateTo,
  );

  const clearFilters = (): void => {
    setSearch("");
    setStatusFilter("");
    setActionFilter("");
    setAgentFilter("");
    setPriorityFilter("");
    setDateFrom("");
    setDateTo("");
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 border-b border-border pb-6 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
            Human Approval Center
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Review sensitive AI agent action requests, verify evidence, and record
            governed supervisor decisions.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {!approvalsQuery.isLoading && result && !result.supported ? (
            <Badge variant="secondary">Endpoint Pending</Badge>
          ) : null}
          <Button asChild variant="outline" size="sm">
            <Link to="/approvals/history">
              <History className="h-4 w-4" aria-hidden="true" />
              <span>Approval History</span>
            </Link>
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => void approvalsQuery.refetch()}
            disabled={approvalsQuery.isFetching}
          >
            <RefreshCw
              className={
                approvalsQuery.isFetching ? "h-4 w-4 animate-spin" : "h-4 w-4"
              }
              aria-hidden="true"
            />
            <span>Refresh</span>
          </Button>
        </div>
      </div>

      <ApprovalKpiCards
        overview={payload?.overview}
        isLoading={approvalsQuery.isLoading}
        isSupported={isSupported}
      />

      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <CheckSquare className="h-4 w-4 text-accent" aria-hidden="true" />
              <CardTitle className="text-base">Approval Queue</CardTitle>
            </div>
            {hasFilters ? (
              <Button type="button" variant="ghost" size="sm" onClick={clearFilters}>
                Clear filters
              </Button>
            ) : null}
          </div>
          <CardDescription>
            Pending and historical human-in-the-loop governance requests.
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
                placeholder="Search ID, order, or customer..."
                aria-label="Search approvals"
                className="pl-9 pr-9"
              />
              {search ? (
                <button
                  type="button"
                  onClick={() => setSearch("")}
                  aria-label="Clear approval search"
                  className="absolute top-1/2 right-2.5 -translate-y-1/2 text-muted-foreground hover:text-foreground"
                >
                  <X className="h-4 w-4" aria-hidden="true" />
                </button>
              ) : null}
            </div>

            <select
              aria-label="Filter by approval status"
              value={statusFilter}
              onChange={(e) =>
                setStatusFilter(e.target.value as ApprovalStatus | "")
              }
              className="h-10 rounded-md border border-input bg-card px-3 text-sm text-foreground"
            >
              <option value="">All statuses</option>
              <option value="pending">Pending Review</option>
              <option value="approved">Approved</option>
              <option value="rejected">Rejected</option>
              <option value="expired">Expired</option>
            </select>

            <select
              aria-label="Filter by action type"
              value={actionFilter}
              onChange={(e) => setActionFilter(e.target.value)}
              className="h-10 rounded-md border border-input bg-card px-3 text-sm text-foreground"
            >
              <option value="">All action types</option>
              <option value="refund_request">Refund Request</option>
              <option value="order_cancellation">Order Cancellation</option>
              <option value="return_approval">Return Approval</option>
              <option value="customer_account_change">Account Change</option>
              <option value="high_value_transaction">High-Value Transaction</option>
              <option value="inventory_adjustment">Inventory Adjustment</option>
            </select>

            <select
              aria-label="Filter by priority"
              value={priorityFilter}
              onChange={(e) =>
                setPriorityFilter(e.target.value as ApprovalPriority | "")
              }
              className="h-10 rounded-md border border-input bg-card px-3 text-sm text-foreground"
            >
              <option value="">All priorities</option>
              <option value="urgent">Urgent</option>
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
            </select>

            <div className="flex items-center gap-1.5">
              <select
                aria-label="Sort approvals"
                value={sortBy}
                onChange={(e) =>
                  setSortBy(
                    e.target.value as "requested_at" | "expires_at" | "priority",
                  )
                }
                className="h-10 flex-1 rounded-md border border-input bg-card px-2.5 text-sm text-foreground"
              >
                <option value="requested_at">Requested At</option>
                <option value="expires_at">Expires At</option>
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
              value={agentFilter}
              onChange={(e) => setAgentFilter(e.target.value)}
              placeholder="Filter agent..."
              aria-label="Filter by requesting agent"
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

          {/* States */}
          {approvalsQuery.isLoading ? (
            <div className="space-y-2" aria-label="Loading approvals">
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
            </div>
          ) : approvalsQuery.isError ? (
            <div className="flex flex-col items-start justify-between gap-3 rounded-lg border border-destructive/30 bg-red-50/40 p-4 sm:flex-row sm:items-center">
              <div className="flex items-start gap-2.5 text-sm text-destructive">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                <div>
                  <p className="font-medium">Unable to load approval queue</p>
                  <p className="text-xs text-muted-foreground">
                    The backend returned an error while fetching approval requests.
                  </p>
                </div>
              </div>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => void approvalsQuery.refetch()}
              >
                Retry
              </Button>
            </div>
          ) : result && !result.supported ? (
            <div className="flex items-start gap-3 rounded-lg border border-dashed border-border bg-muted/20 p-4 text-sm text-muted-foreground">
              <Info className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
              <div className="space-y-1">
                <p className="font-medium text-foreground">
                  Human-in-the-loop approval endpoint is not yet exposed by the backend
                </p>
                <p className="text-xs">
                  The backend does not currently expose{" "}
                  <code className="rounded bg-muted px-1">{result.endpoint}</code>.
                  Approval requests and governance decisions are never simulated on
                  the frontend.
                </p>
              </div>
            </div>
          ) : items.length === 0 ? (
            <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-border bg-muted/20 p-8 text-center">
              <CheckSquare
                className="mb-2 h-8 w-8 text-muted-foreground"
                aria-hidden="true"
              />
              <p className="text-sm font-medium text-foreground">
                No matching approval requests
              </p>
              <p className="mt-1 text-xs text-muted-foreground">
                {hasFilters
                  ? "Try clearing or adjusting your active filters."
                  : "There are currently no approval requests in the queue."}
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
                      <th className="px-4 py-3 font-medium">Request ID</th>
                      <th className="px-4 py-3 font-medium">Requested Action</th>
                      <th className="px-4 py-3 font-medium">Agent</th>
                      <th className="px-4 py-3 font-medium">Customer / Order</th>
                      <th className="px-4 py-3 font-medium">Amount</th>
                      <th className="px-4 py-3 font-medium">Priority</th>
                      <th className="px-4 py-3 font-medium">Status</th>
                      <th className="px-4 py-3 font-medium">Requested</th>
                      <th className="px-4 py-3 font-medium">Expires</th>
                      <th className="px-4 py-3 text-right font-medium">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border bg-card">
                    {items.map((item) => (
                      <tr key={item.approval_id} className="hover:bg-muted/20">
                        <td className="px-4 py-3 font-mono text-xs text-foreground">
                          {item.approval_id}
                        </td>
                        <td className="px-4 py-3 text-xs font-medium text-foreground">
                          {item.action_label}
                        </td>
                        <td className="px-4 py-3 text-xs text-foreground">
                          {item.agent_name}
                        </td>
                        <td className="px-4 py-3 text-xs text-muted-foreground">
                          <div>{item.customer_reference || "—"}</div>
                          {item.order_number ? (
                            <div className="font-mono">{item.order_number}</div>
                          ) : null}
                        </td>
                        <td className="px-4 py-3 text-xs font-medium text-foreground">
                          {formatAmount(item.requested_amount, item.currency)}
                        </td>
                        <td className="px-4 py-3">
                          <ApprovalPriorityBadge priority={item.priority} />
                        </td>
                        <td className="px-4 py-3">
                          <ApprovalStatusBadge status={item.status} />
                        </td>
                        <td className="px-4 py-3 text-xs text-muted-foreground">
                          {formatDateTime(item.requested_at)}
                        </td>
                        <td className="px-4 py-3 text-xs text-muted-foreground">
                          {formatDateTime(item.expires_at)}
                        </td>
                        <td className="px-4 py-3 text-right">
                          <Button asChild variant="outline" size="sm">
                            <Link to={`/approvals/${item.approval_id}`}>
                              <span>Review</span>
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
