import * as React from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  Bot,
  CheckSquare,
  Cpu,
  Database,
  Info,
  RefreshCw,
  Server,
  Wrench,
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
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/features/auth/hooks/use-auth";
import {
  useAiStatus,
  useHealthStatus,
  useReadinessStatus,
} from "@/features/dashboard/hooks/use-console-status";

interface PendingMetricCardProps {
  title: string;
  description: string;
  to: string;
  icon: React.ComponentType<{ className?: string }>;
}

function PendingMetricCard({
  title,
  description,
  to,
  icon: Icon,
}: PendingMetricCardProps): React.JSX.Element {
  return (
    <Link to={to} className="block transition-opacity hover:opacity-90">
      <Card>
        <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
          <CardTitle className="text-sm font-medium text-muted-foreground">
            {title}
          </CardTitle>
          <Icon className="h-4 w-4 text-accent" aria-hidden="true" />
        </CardHeader>
        <CardContent className="space-y-1">
          <p className="text-lg font-semibold text-muted-foreground">—</p>
          <p className="text-xs text-muted-foreground">{description}</p>
        </CardContent>
      </Card>
    </Link>
  );
}

export function OverviewPage(): React.JSX.Element {
  const { user } = useAuth();
  const health = useHealthStatus();
  const readiness = useReadinessStatus();
  const aiStatus = useAiStatus();

  const handleRefresh = (): void => {
    void health.refetch();
    void readiness.refetch();
    void aiStatus.refetch();
  };

  return (
    <div className="space-y-8">
      <div className="flex flex-col gap-4 border-b border-border pb-6 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
            Agent Console Overview
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Welcome back, {user?.first_name} {user?.last_name}. Monitor AI runtime
            availability, agent registry status, and operational diagnostics.
          </p>
        </div>

        <Button type="button" variant="outline" size="sm" onClick={handleRefresh}>
          <RefreshCw className="h-4 w-4" aria-hidden="true" />
          <span>Refresh status</span>
        </Button>
      </div>

      {/* Live Backend Diagnostics */}
      <section aria-label="Live runtime diagnostics" className="grid gap-6 md:grid-cols-3">
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="flex items-center gap-2 text-base">
              <Server className="h-4 w-4 text-accent" aria-hidden="true" />
              <span>API Liveness</span>
            </CardTitle>
            <CardDescription>GET /api/v1/health</CardDescription>
          </CardHeader>
          <CardContent>
            {health.isLoading ? (
              <Skeleton className="h-6 w-24" />
            ) : health.isError ? (
              <Badge variant="destructive">Unreachable</Badge>
            ) : (
              <Badge variant="success">Status: {health.data?.status ?? "ok"}</Badge>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="flex items-center gap-2 text-base">
              <Database className="h-4 w-4 text-accent" aria-hidden="true" />
              <span>Infrastructure Readiness</span>
            </CardTitle>
            <CardDescription>PostgreSQL &amp; Redis checks</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-2">
            {readiness.isLoading ? (
              <Skeleton className="h-6 w-36" />
            ) : readiness.isError ? (
              <Badge variant="destructive">Not Ready</Badge>
            ) : (
              <>
                <Badge
                  variant={
                    readiness.data?.checks.database === "ok" ? "success" : "destructive"
                  }
                >
                  DB: {readiness.data?.checks.database ?? "unknown"}
                </Badge>
                <Badge
                  variant={
                    readiness.data?.checks.redis === "ok" ? "success" : "destructive"
                  }
                >
                  Redis: {readiness.data?.checks.redis ?? "unknown"}
                </Badge>
              </>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="flex items-center gap-2 text-base">
              <Bot className="h-4 w-4 text-accent" aria-hidden="true" />
              <span>Groq AI Assistant Runtime</span>
            </CardTitle>
            <CardDescription>GET /api/v1/ai/status</CardDescription>
          </CardHeader>
          <CardContent className="space-y-1.5">
            {aiStatus.isLoading ? (
              <Skeleton className="h-6 w-32" />
            ) : aiStatus.isError ? (
              <Badge variant="destructive">Unavailable</Badge>
            ) : (
              <>
                <Badge variant={aiStatus.data?.available ? "success" : "warning"}>
                  {aiStatus.data?.available ? "Online" : "Not Configured"}
                </Badge>
                <p className="text-xs text-muted-foreground">
                  {aiStatus.data?.model
                    ? `Active model: ${aiStatus.data.model}`
                    : "No active model reported"}
                </p>
              </>
            )}
          </CardContent>
        </Card>
      </section>

      {/* Operational Telemetry (Backend Endpoints Pending) */}
      <section aria-label="Agent operational metrics" className="space-y-3">
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-sm font-semibold uppercase tracking-wider text-muted-foreground">
            Agent Telemetry (Backend Endpoints Pending)
          </h2>
          <Button asChild variant="outline" size="sm">
            <Link to="/agents">View Agent Registry</Link>
          </Button>
        </div>

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <PendingMetricCard
            title="Configured Agents"
            description="Backend agent registry endpoint pending"
            to="/agents"
            icon={Cpu}
          />
          <PendingMetricCard
            title="Tool Executions"
            description="Backend execution telemetry pending"
            to="/executions"
            icon={Wrench}
          />
          <PendingMetricCard
            title="Pending Approvals"
            description="Backend human-approval queue pending"
            to="/approvals"
            icon={CheckSquare}
          />
          <PendingMetricCard
            title="Open Escalations"
            description="Backend escalation queue pending"
            to="/escalations"
            icon={AlertTriangle}
          />
        </div>
      </section>

      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <Info className="h-4 w-4 text-accent" aria-hidden="true" />
            <CardTitle className="text-base">Recent Agent Activity</CardTitle>
          </div>
          <CardDescription>
            LangGraph execution traces and supervisor handoff logs
          </CardDescription>
        </CardHeader>
        <CardContent>
          <p className="text-sm text-muted-foreground">
            The backend currently exposes the customer-facing{" "}
            <code className="rounded bg-muted px-1">/api/v1/ai</code> chat service.
            Admin agent telemetry, tool execution logs, approval queues, and escalation
            APIs are not yet implemented in{" "}
            <code className="rounded bg-muted px-1">/api/v1</code>, so operational counts
            are omitted rather than simulated.
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
