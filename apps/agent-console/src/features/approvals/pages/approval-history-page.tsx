import * as React from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  ArrowLeft,
  ChevronLeft,
  ChevronRight,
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
import { ApprovalStatusBadge } from "@/features/approvals/components/approval-badges";
import { useApprovalHistory } from "@/features/approvals/hooks/use-approvals";
import type { ApprovalHistoryParams } from "@/features/approvals/types/approval.types";
import { formatDateTime } from "@/lib/utils";

const PAGE_SIZE = 10;

export function ApprovalHistoryPage(): React.JSX.Element {
  const [search, setSearch] = React.useState("");
  const [decision, setDecision] = React.useState<
    "approved" | "rejected" | "expired" | ""
  >("");
  const [actionType, setActionType] = React.useState("");
  const [agentName, setAgentName] = React.useState("");
  const [dateFrom, setDateFrom] = React.useState("");
  const [dateTo, setDateTo] = React.useState("");
  const [page, setPage] = React.useState(1);

  const params: ApprovalHistoryParams = React.useMemo(
    () => ({
      page,
      page_size: PAGE_SIZE,
      search: search.trim() || undefined,
      decision: decision || undefined,
      action_type: actionType || undefined,
      agent_name: agentName.trim() || undefined,
      date_from: dateFrom || undefined,
      date_to: dateTo || undefined,
    }),
    [page, search, decision, actionType, agentName, dateFrom, dateTo],
  );

  const historyQuery = useApprovalHistory(params);
  const result = historyQuery.data;
  const payload = result?.supported ? result.data : undefined;
  const items = payload?.items ?? [];
  const total = payload?.total ?? 0;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  React.useEffect(() => {
    setPage(1);
  }, [search, decision, actionType, agentName, dateFrom, dateTo]);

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
          onClick={() => void historyQuery.refetch()}
          disabled={historyQuery.isFetching}
        >
          <RefreshCw
            className={historyQuery.isFetching ? "h-4 w-4 animate-spin" : "h-4 w-4"}
            aria-hidden="true"
          />
          <span>Refresh</span>
        </Button>
      </div>

      <div className="border-b border-border pb-4">
        <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
          Approval Audit History
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Immutable record of human-in-the-loop governance decisions (read-only).
        </p>
      </div>

      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <History className="h-4 w-4 text-accent" aria-hidden="true" />
            <CardTitle className="text-base">Historical Decisions</CardTitle>
          </div>
          <CardDescription>
            Historical approval decisions cannot be edited after recording.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            <div className="relative lg:col-span-2">
              <Search
                className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-muted-foreground"
                aria-hidden="true"
              />
              <Input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search request ID or reviewer..."
                aria-label="Search approval history"
                className="pl-9 pr-9"
              />
              {search ? (
                <button
                  type="button"
                  onClick={() => setSearch("")}
                  aria-label="Clear history search"
                  className="absolute top-1/2 right-2.5 -translate-y-1/2 text-muted-foreground hover:text-foreground"
                >
                  <X className="h-4 w-4" aria-hidden="true" />
                </button>
              ) : null}
            </div>

            <select
              aria-label="Filter by decision"
              value={decision}
              onChange={(e) =>
                setDecision(
                  e.target.value as "approved" | "rejected" | "expired" | "",
                )
              }
              className="h-10 rounded-md border border-input bg-card px-3 text-sm text-foreground"
            >
              <option value="">All decisions</option>
              <option value="approved">Approved</option>
              <option value="rejected">Rejected</option>
              <option value="expired">Expired</option>
            </select>

            <Input
              value={actionType}
              onChange={(e) => setActionType(e.target.value)}
              placeholder="Filter action type..."
              aria-label="Filter by action type"
            />

            <Input
              value={agentName}
              onChange={(e) => setAgentName(e.target.value)}
              placeholder="Filter agent..."
              aria-label="Filter by agent"
            />
          </div>

          <div className="flex flex-wrap items-center gap-3 text-xs text-muted-foreground">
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

          {historyQuery.isLoading ? (
            <div className="space-y-2">
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
            </div>
          ) : historyQuery.isError ? (
            <div className="flex flex-col items-start justify-between gap-3 rounded-lg border border-destructive/30 bg-red-50/40 p-4 sm:flex-row sm:items-center">
              <div className="flex items-start gap-2.5 text-sm text-destructive">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                <span>Unable to load approval history.</span>
              </div>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => void historyQuery.refetch()}
              >
                Retry
              </Button>
            </div>
          ) : result && !result.supported ? (
            <div className="flex items-start gap-2.5 rounded-lg border border-dashed border-border bg-muted/20 p-4 text-xs text-muted-foreground">
              <Info className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
              <span>
                Approval audit history endpoint{" "}
                <code className="rounded bg-muted px-1">{result.endpoint}</code> is not
                yet exposed by the backend.
              </span>
            </div>
          ) : items.length === 0 ? (
            <div className="rounded-lg border border-dashed border-border bg-muted/20 p-8 text-center text-sm text-muted-foreground">
              No historical approval decisions found.
            </div>
          ) : (
            <>
              <div className="overflow-x-auto rounded-lg border border-border">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-border bg-muted/40 text-xs uppercase text-muted-foreground">
                    <tr>
                      <th className="px-4 py-3 font-medium">Request</th>
                      <th className="px-4 py-3 font-medium">Action</th>
                      <th className="px-4 py-3 font-medium">Agent</th>
                      <th className="px-4 py-3 font-medium">Reviewer</th>
                      <th className="px-4 py-3 font-medium">Decision</th>
                      <th className="px-4 py-3 font-medium">Reason</th>
                      <th className="px-4 py-3 font-medium">Decided At</th>
                      <th className="px-4 py-3 font-medium">References</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border bg-card">
                    {items.map((item) => (
                      <tr key={item.approval_id} className="hover:bg-muted/20">
                        <td className="px-4 py-3 font-mono text-xs">
                          <Link
                            to={`/approvals/${item.approval_id}`}
                            className="text-accent hover:underline"
                          >
                            {item.approval_id}
                          </Link>
                        </td>
                        <td className="px-4 py-3 text-xs font-medium text-foreground">
                          {item.action_label}
                        </td>
                        <td className="px-4 py-3 text-xs text-foreground">
                          {item.agent_name}
                        </td>
                        <td className="px-4 py-3 text-xs text-foreground">
                          {item.reviewer_name || "—"}
                        </td>
                        <td className="px-4 py-3">
                          <ApprovalStatusBadge status={item.decision} />
                        </td>
                        <td className="px-4 py-3 text-xs text-muted-foreground">
                          {item.decision_reason || "—"}
                        </td>
                        <td className="px-4 py-3 text-xs text-muted-foreground">
                          {formatDateTime(item.decided_at)}
                        </td>
                        <td className="px-4 py-3 text-xs">
                          <div className="flex flex-wrap gap-2">
                            {item.execution_id ? (
                              <Link
                                to={`/executions/${item.execution_id}`}
                                className="font-mono text-accent hover:underline"
                              >
                                Exec
                              </Link>
                            ) : null}
                            {item.conversation_id ? (
                              <Link
                                to={`/conversations/${item.conversation_id}`}
                                className="font-mono text-accent hover:underline"
                              >
                                Conv
                              </Link>
                            ) : null}
                            {!item.execution_id && !item.conversation_id ? (
                              <Badge variant="secondary">None</Badge>
                            ) : null}
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
                <span>
                  Page {page} of {totalPages}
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
