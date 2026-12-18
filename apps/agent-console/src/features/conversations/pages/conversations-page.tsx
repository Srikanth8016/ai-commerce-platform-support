import * as React from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  ArrowUpDown,
  ChevronLeft,
  ChevronRight,
  ExternalLink,
  Info,
  MessageSquare,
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
import { ConversationKpiCards } from "@/features/conversations/components/conversation-kpi-cards";
import { useConversationsList } from "@/features/conversations/hooks/use-conversations";
import type {
  ConversationLifecycleStatus,
  ConversationSortField,
  SortDirection,
} from "@/features/conversations/types/conversation.types";
import { formatDateTime } from "@/lib/utils";

const PAGE_SIZE = 10;

export function ConversationsPage(): React.JSX.Element {
  const conversationsQuery = useConversationsList();
  const conversations = conversationsQuery.data ?? [];

  const [search, setSearch] = React.useState("");
  const [statusFilter, setStatusFilter] = React.useState<
    "all" | ConversationLifecycleStatus
  >("all");
  const [agentFilter, setAgentFilter] = React.useState("all");
  const [escalationFilter, setEscalationFilter] = React.useState<
    "all" | "escalated" | "standard"
  >("all");
  const [dateFrom, setDateFrom] = React.useState("");
  const [dateTo, setDateTo] = React.useState("");
  const [sortField, setSortField] =
    React.useState<ConversationSortField>("updated_at");
  const [sortDirection, setSortDirection] = React.useState<SortDirection>("desc");
  const [page, setPage] = React.useState(1);

  const availableAgents = React.useMemo(() => {
    const names = new Set<string>(["Customer AI Assistant"]);
    for (const item of conversations) {
      if (item.current_agent) names.add(item.current_agent);
    }
    return Array.from(names);
  }, [conversations]);

  const filteredConversations = React.useMemo(() => {
    const term = search.trim().toLowerCase();
    const fromTime = dateFrom ? new Date(`${dateFrom}T00:00:00`).getTime() : null;
    const toTime = dateTo ? new Date(`${dateTo}T23:59:59.999`).getTime() : null;

    const filtered = conversations.filter((item) => {
      if (statusFilter !== "all" && item.status !== statusFilter) {
        return false;
      }
      const agentName = item.current_agent || "Customer AI Assistant";
      if (agentFilter !== "all" && agentName !== agentFilter) {
        return false;
      }
      if (escalationFilter === "escalated" && !item.is_escalated) {
        return false;
      }
      if (escalationFilter === "standard" && item.is_escalated) {
        return false;
      }
      const updatedMs = new Date(item.updated_at).getTime();
      if (fromTime !== null && !Number.isNaN(updatedMs) && updatedMs < fromTime) {
        return false;
      }
      if (toTime !== null && !Number.isNaN(updatedMs) && updatedMs > toTime) {
        return false;
      }
      if (!term) return true;
      return (
        item.conversation_id.toLowerCase().includes(term) ||
        item.title.toLowerCase().includes(term) ||
        (item.customer_reference?.toLowerCase().includes(term) ?? false)
      );
    });

    return [...filtered].sort((a, b) => {
      let comparison = 0;
      if (sortField === "message_count") {
        comparison = a.message_count - b.message_count;
      } else if (sortField === "title") {
        comparison = a.title.localeCompare(b.title);
      } else {
        comparison =
          new Date(a.updated_at).getTime() - new Date(b.updated_at).getTime();
      }
      return sortDirection === "asc" ? comparison : -comparison;
    });
  }, [
    conversations,
    search,
    statusFilter,
    agentFilter,
    escalationFilter,
    dateFrom,
    dateTo,
    sortField,
    sortDirection,
  ]);

  const totalPages = Math.max(1, Math.ceil(filteredConversations.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const paginatedItems = React.useMemo(() => {
    const start = (safePage - 1) * PAGE_SIZE;
    return filteredConversations.slice(start, start + PAGE_SIZE);
  }, [filteredConversations, safePage]);

  React.useEffect(() => {
    setPage(1);
  }, [search, statusFilter, agentFilter, escalationFilter, dateFrom, dateTo]);

  const hasFilters = Boolean(
    search ||
      statusFilter !== "all" ||
      agentFilter !== "all" ||
      escalationFilter !== "all" ||
      dateFrom ||
      dateTo,
  );

  const clearFilters = (): void => {
    setSearch("");
    setStatusFilter("all");
    setAgentFilter("all");
    setEscalationFilter("all");
    setDateFrom("");
    setDateTo("");
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-4 border-b border-border pb-6 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
            AI Conversations
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Conversation monitoring, agent activity inspection, and supervisor traces.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Badge variant="secondary">Admin Endpoint Pending</Badge>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => void conversationsQuery.refetch()}
            disabled={conversationsQuery.isFetching}
          >
            <RefreshCw
              className={
                conversationsQuery.isFetching ? "h-4 w-4 animate-spin" : "h-4 w-4"
              }
              aria-hidden="true"
            />
            <span>Refresh</span>
          </Button>
        </div>
      </div>

      {/* Backend Scope Notice */}
      <div className="flex items-start gap-3 rounded-xl border border-dashed border-border bg-muted/20 p-4 text-sm text-muted-foreground">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
        <div className="space-y-1">
          <p className="font-medium text-foreground">
            Admin conversations listing endpoint is not yet exposed by the backend
          </p>
          <p className="text-xs">
            The table below queries{" "}
            <code className="rounded bg-muted px-1">GET /api/v1/ai/conversations</code>,
            which returns only the currently authenticated user&apos;s own AI sessions.
            Cross-customer supervisor monitoring requires{" "}
            <code className="rounded bg-muted px-1">
              GET /api/v1/admin/ai/conversations
            </code>
            .
          </p>
        </div>
      </div>

      {/* Monitoring Dashboard KPIs */}
      <ConversationKpiCards
        conversations={conversations}
        isLoading={conversationsQuery.isLoading}
        isError={conversationsQuery.isError}
      />

      {/* Search & Filters */}
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <MessageSquare className="h-4 w-4 text-accent" aria-hidden="true" />
              <CardTitle className="text-base">Conversation Directory</CardTitle>
            </div>
            {hasFilters ? (
              <Button type="button" variant="ghost" size="sm" onClick={clearFilters}>
                Clear filters
              </Button>
            ) : null}
          </div>
          <CardDescription>
            Search and filter available AI conversation summaries without loading full
            transcripts upfront.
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
                placeholder="Search ID, title, or customer..."
                aria-label="Search conversations"
                className="pl-9 pr-9"
              />
              {search ? (
                <button
                  type="button"
                  onClick={() => setSearch("")}
                  aria-label="Clear conversation search"
                  className="absolute top-1/2 right-2.5 -translate-y-1/2 text-muted-foreground hover:text-foreground"
                >
                  <X className="h-4 w-4" aria-hidden="true" />
                </button>
              ) : null}
            </div>

            <select
              aria-label="Filter by status"
              value={statusFilter}
              onChange={(e) =>
                setStatusFilter(
                  e.target.value as "all" | ConversationLifecycleStatus,
                )
              }
              className="h-10 rounded-md border border-input bg-card px-3 text-sm text-foreground"
            >
              <option value="all">All statuses</option>
              <option value="active">Active</option>
              <option value="completed">Completed</option>
              <option value="failed">Failed</option>
              <option value="escalated">Escalated</option>
              <option value="awaiting_human">Awaiting Human</option>
            </select>

            <select
              aria-label="Filter by agent"
              value={agentFilter}
              onChange={(e) => setAgentFilter(e.target.value)}
              className="h-10 rounded-md border border-input bg-card px-3 text-sm text-foreground"
            >
              <option value="all">All agents</option>
              {availableAgents.map((agent) => (
                <option key={agent} value={agent}>
                  {agent}
                </option>
              ))}
            </select>

            <select
              aria-label="Filter by escalation"
              value={escalationFilter}
              onChange={(e) =>
                setEscalationFilter(
                  e.target.value as "all" | "escalated" | "standard",
                )
              }
              className="h-10 rounded-md border border-input bg-card px-3 text-sm text-foreground"
            >
              <option value="all">All escalation states</option>
              <option value="escalated">Escalated only</option>
              <option value="standard">Non-escalated</option>
            </select>

            <div className="flex items-center gap-1.5">
              <select
                aria-label="Sort conversations"
                value={sortField}
                onChange={(e) =>
                  setSortField(e.target.value as ConversationSortField)
                }
                className="h-10 flex-1 rounded-md border border-input bg-card px-2.5 text-sm text-foreground"
              >
                <option value="updated_at">Last Activity</option>
                <option value="message_count">Message Count</option>
                <option value="title">Title</option>
              </select>
              <Button
                type="button"
                variant="outline"
                size="icon"
                aria-label={`Toggle sort direction (${sortDirection})`}
                onClick={() =>
                  setSortDirection((prev) => (prev === "asc" ? "desc" : "asc"))
                }
              >
                <ArrowUpDown className="h-4 w-4" aria-hidden="true" />
              </Button>
            </div>
          </div>

          {/* Date Range Filters */}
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

          {/* States: Loading / Error / Empty / Table */}
          {conversationsQuery.isLoading ? (
            <div className="space-y-2" aria-label="Loading conversations">
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
            </div>
          ) : conversationsQuery.isError ? (
            <div className="flex flex-col items-start justify-between gap-3 rounded-lg border border-destructive/30 bg-red-50/40 p-4 sm:flex-row sm:items-center">
              <div className="flex items-start gap-2.5 text-sm text-destructive">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                <div>
                  <p className="font-medium">Unable to load conversations</p>
                  <p className="text-xs text-muted-foreground">
                    The backend AI conversation service returned an error.
                  </p>
                </div>
              </div>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => void conversationsQuery.refetch()}
              >
                Retry
              </Button>
            </div>
          ) : paginatedItems.length === 0 ? (
            <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-border bg-muted/20 p-8 text-center">
              <MessageSquare
                className="mb-2 h-8 w-8 text-muted-foreground"
                aria-hidden="true"
              />
              <p className="text-sm font-medium text-foreground">
                {conversations.length === 0
                  ? "No AI conversations recorded for this account"
                  : "No matching conversations"}
              </p>
              <p className="mt-1 max-w-md text-xs text-muted-foreground">
                {conversations.length === 0
                  ? "Cross-customer conversations will appear here once GET /api/v1/admin/ai/conversations is implemented."
                  : "Try adjusting your search query, status, or date filters."}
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
                      <th className="px-4 py-3 font-medium">Conversation</th>
                      <th className="px-4 py-3 font-medium">Customer Ref</th>
                      <th className="px-4 py-3 font-medium">Agent</th>
                      <th className="px-4 py-3 font-medium">Status</th>
                      <th className="px-4 py-3 font-medium">Messages</th>
                      <th className="px-4 py-3 font-medium">Last Activity</th>
                      <th className="px-4 py-3 font-medium">Outcome</th>
                      <th className="px-4 py-3 text-right font-medium">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border bg-card">
                    {paginatedItems.map((item) => (
                      <tr key={item.conversation_id} className="hover:bg-muted/20">
                        <td className="px-4 py-3">
                          <div className="font-medium text-foreground">
                            {item.title}
                          </div>
                          <div className="font-mono text-xs text-muted-foreground">
                            {item.conversation_id}
                          </div>
                        </td>
                        <td className="px-4 py-3 text-xs text-muted-foreground">
                          {item.customer_reference || "Own Session"}
                        </td>
                        <td className="px-4 py-3 text-xs text-foreground">
                          {item.current_agent || "Customer AI Assistant"}
                        </td>
                        <td className="px-4 py-3">
                          <Badge variant={item.status ? "default" : "secondary"}>
                            {item.status || "Not provided"}
                          </Badge>
                        </td>
                        <td className="px-4 py-3 text-xs text-foreground">
                          {item.message_count}
                        </td>
                        <td className="px-4 py-3 text-xs text-muted-foreground">
                          {formatDateTime(item.updated_at)}
                        </td>
                        <td className="px-4 py-3 text-xs text-muted-foreground">
                          {item.outcome || "—"}
                        </td>
                        <td className="px-4 py-3 text-right">
                          <Button asChild variant="outline" size="sm">
                            <Link to={`/conversations/${item.conversation_id}`}>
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

              {/* Pagination */}
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
                <span>
                  Showing {(safePage - 1) * PAGE_SIZE + 1}–
                  {Math.min(safePage * PAGE_SIZE, filteredConversations.length)} of{" "}
                  {filteredConversations.length}
                </span>
                <div className="flex items-center gap-2">
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={safePage <= 1}
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                  >
                    <ChevronLeft className="h-4 w-4" aria-hidden="true" />
                    <span>Previous</span>
                  </Button>
                  <span>
                    Page {safePage} of {totalPages}
                  </span>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={safePage >= totalPages}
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
