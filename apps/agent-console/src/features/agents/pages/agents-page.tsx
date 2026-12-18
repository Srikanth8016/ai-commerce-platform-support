import * as React from "react";
import { Link } from "react-router-dom";
import { ArrowRight, Bot, Cpu, Info, RefreshCw, Search, X } from "lucide-react";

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
import { PLANNED_AGENTS } from "@/features/agents/data/planned-agents";
import { useAiStatus } from "@/features/dashboard/hooks/use-console-status";

export function AgentsPage(): React.JSX.Element {
  const aiStatus = useAiStatus();
  const [search, setSearch] = React.useState("");
  const [typeFilter, setTypeFilter] = React.useState("");
  const [statusFilter, setStatusFilter] = React.useState<"" | "live" | "planned">("");

  const agentTypes = React.useMemo(() => {
    return Array.from(new Set(PLANNED_AGENTS.map((a) => a.agentType)));
  }, []);

  const showLiveService = statusFilter === "" || statusFilter === "live";
  const showPlannedSpecs = statusFilter === "" || statusFilter === "planned";

  const filteredAgents = React.useMemo(() => {
    if (!showPlannedSpecs) return [];
    const term = search.trim().toLowerCase();
    return PLANNED_AGENTS.filter((agent) => {
      if (typeFilter && agent.agentType !== typeFilter) return false;
      if (!term) return true;
      return (
        agent.name.toLowerCase().includes(term) ||
        agent.description.toLowerCase().includes(term) ||
        agent.plannedCapabilities.some((cap) => cap.toLowerCase().includes(term))
      );
    });
  }, [search, typeFilter, showPlannedSpecs]);

  const hasFilters = Boolean(search || typeFilter || statusFilter);

  const clearFilters = (): void => {
    setSearch("");
    setTypeFilter("");
    setStatusFilter("");
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 border-b border-border pb-6 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
            Agent Registry
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Runtime status of backend AI services and planned multi-agent specifications.
          </p>
        </div>

        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={() => void aiStatus.refetch()}
          disabled={aiStatus.isFetching}
        >
          <RefreshCw
            className={aiStatus.isFetching ? "h-4 w-4 animate-spin" : "h-4 w-4"}
            aria-hidden="true"
          />
          <span>Refresh registry</span>
        </Button>
      </div>

      {/* Search & Filters */}
      <div className="grid gap-3 rounded-xl border border-border bg-card p-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="relative">
          <Search
            className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-muted-foreground"
            aria-hidden="true"
          />
          <Input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search agents or capabilities..."
            aria-label="Search agents"
            className="pl-9 pr-9"
          />
          {search ? (
            <button
              type="button"
              onClick={() => setSearch("")}
              aria-label="Clear agent search"
              className="absolute top-1/2 right-2.5 -translate-y-1/2 text-muted-foreground hover:text-foreground"
            >
              <X className="h-4 w-4" />
            </button>
          ) : null}
        </div>

        <select
          aria-label="Filter by agent type"
          value={typeFilter}
          onChange={(e) => setTypeFilter(e.target.value)}
          className="flex h-10 w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground"
        >
          <option value="">All agent types</option>
          {agentTypes.map((t) => (
            <option key={t} value={t}>
              {t}
            </option>
          ))}
        </select>

        <select
          aria-label="Filter by status"
          value={statusFilter}
          onChange={(e) =>
            setStatusFilter(e.target.value as "" | "live" | "planned")
          }
          className="flex h-10 w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground"
        >
          <option value="">All statuses</option>
          <option value="live">Active (Live)</option>
          <option value="planned">Planned</option>
        </select>

        {hasFilters ? (
          <div className="flex items-center">
            <Button type="button" variant="ghost" size="sm" onClick={clearFilters}>
              <X className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Clear filters</span>
            </Button>
          </div>
        ) : null}
      </div>

      {/* Live Backend Service */}
      {showLiveService ? (
        <Card>
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Bot className="h-5 w-5 text-accent" aria-hidden="true" />
                <CardTitle className="text-base">
                  Customer AI Shopping &amp; Support Assistant
                </CardTitle>
              </div>
              {aiStatus.isLoading ? (
                <Skeleton className="h-5 w-24" />
              ) : aiStatus.isError ? (
                <Badge variant="destructive">Unavailable</Badge>
              ) : (
                <Badge variant={aiStatus.data?.available ? "success" : "warning"}>
                  {aiStatus.data?.available ? "Active (Live)" : "Not Configured"}
                </Badge>
              )}
            </div>
            <CardDescription>
              Live endpoint: <code className="rounded bg-muted px-1">/api/v1/ai/chat</code>
              {aiStatus.data?.model ? ` · Model: ${aiStatus.data.model}` : ""}
            </CardDescription>
          </CardHeader>
        </Card>
      ) : null}

      {/* Honest Registry Notice */}
      <div className="flex items-start gap-3 rounded-xl border border-dashed border-border bg-muted/30 p-4 text-xs text-muted-foreground">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
        <span>
          Dedicated LangGraph multi-agent registry endpoints (
          <code className="rounded bg-muted px-1">/api/v1/admin/ai/agents</code>) and
          configuration endpoints are not yet implemented on the backend. Planned agents
          remain labelled <strong>Planned</strong> rather than falsely marked active.
        </span>
      </div>

      {/* Planned Agent Cards */}
      {filteredAgents.length === 0 ? (
        <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-border bg-card py-12 text-center">
          <Cpu className="mb-3 h-10 w-10 text-muted-foreground/60" aria-hidden="true" />
          <p className="text-base font-semibold text-foreground">
            No matching agent specifications
          </p>
          <p className="mt-1 text-sm text-muted-foreground">
            Clear your search or filters to view all planned agents.
          </p>
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {filteredAgents.map((agent) => (
            <Card key={agent.id} className="flex flex-col justify-between">
              <CardHeader className="pb-3">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Cpu
                      className="h-4 w-4 text-muted-foreground"
                      aria-hidden="true"
                    />
                    <CardTitle className="text-base">{agent.name}</CardTitle>
                  </div>
                  <Badge variant="secondary">Planned</Badge>
                </div>
                <CardDescription className="text-xs">{agent.agentType}</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <p className="text-sm text-muted-foreground">{agent.description}</p>
                <div className="flex flex-wrap gap-1.5">
                  {agent.plannedCapabilities.map((cap) => (
                    <Badge key={cap} variant="secondary" className="text-[11px]">
                      {cap}
                    </Badge>
                  ))}
                </div>
                <Button asChild variant="outline" size="sm" className="w-full">
                  <Link to={`/agents/${agent.id}`}>
                    <span>Inspect Specification</span>
                    <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                  </Link>
                </Button>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
