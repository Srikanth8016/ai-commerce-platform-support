import * as React from "react";
import {
  Activity,
  AlertTriangle,
  Bot,
  CheckCircle2,
  Cpu,
  Database,
  HelpCircle,
  Layers,
  Server,
  Sparkles,
  XCircle,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import type {
  AiStatusResponse,
  HealthResponse,
  ReadinessResponse,
} from "@/features/dashboard/api/console-status-api";
import { formatDateTime } from "@/lib/utils";

type ComponentHealthState =
  | "healthy"
  | "unhealthy"
  | "configured"
  | "unavailable";

interface SystemComponentItem {
  name: string;
  state: ComponentHealthState;
  badgeText: string;
  details: string;
  errorSummary?: string;
  lastCheckedAt: number | null;
  icon: React.ComponentType<{ className?: string }>;
}

function getBadgeVariant(
  state: ComponentHealthState,
): "success" | "destructive" | "warning" | "secondary" {
  switch (state) {
    case "healthy":
      return "success";
    case "unhealthy":
      return "destructive";
    case "configured":
      return "warning";
    case "unavailable":
    default:
      return "secondary";
  }
}

function StateIcon({ state }: { state: ComponentHealthState }): React.JSX.Element {
  switch (state) {
    case "healthy":
      return <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />;
    case "unhealthy":
      return <XCircle className="h-3.5 w-3.5" aria-hidden="true" />;
    case "configured":
      return <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />;
    case "unavailable":
    default:
      return <HelpCircle className="h-3.5 w-3.5" aria-hidden="true" />;
  }
}

interface SystemHealthGridProps {
  healthData?: HealthResponse;
  healthIsLoading: boolean;
  healthIsError: boolean;
  healthUpdatedAt: number;
  readinessData?: ReadinessResponse;
  readinessIsLoading: boolean;
  readinessIsError: boolean;
  readinessUpdatedAt: number;
  aiData?: AiStatusResponse;
  aiIsLoading: boolean;
  aiIsError: boolean;
  aiUpdatedAt: number;
}

export function SystemHealthGrid({
  healthData,
  healthIsLoading,
  healthIsError,
  healthUpdatedAt,
  readinessData,
  readinessIsLoading,
  readinessIsError,
  readinessUpdatedAt,
  aiData,
  aiIsLoading,
  aiIsError,
  aiUpdatedAt,
}: SystemHealthGridProps): React.JSX.Element {
  const isLoading = healthIsLoading || readinessIsLoading || aiIsLoading;

  const dbCheck = readinessData?.checks.database;
  const redisCheck = readinessData?.checks.redis;

  const components: SystemComponentItem[] = [
    {
      name: "Backend API",
      state: healthIsError
        ? "unhealthy"
        : healthData?.status === "ok"
          ? "healthy"
          : "unavailable",
      badgeText: healthIsError
        ? "Unhealthy"
        : healthData?.status === "ok"
          ? "Healthy"
          : "Unknown",
      details: "GET /api/v1/health liveness probe",
      errorSummary: healthIsError ? "Liveness endpoint failed or unreachable." : undefined,
      lastCheckedAt: healthUpdatedAt || null,
      icon: Server,
    },
    {
      name: "PostgreSQL",
      state: readinessIsError
        ? "unhealthy"
        : dbCheck === "ok"
          ? "healthy"
          : dbCheck === "error"
            ? "unhealthy"
            : "unavailable",
      badgeText: readinessIsError
        ? "Unhealthy"
        : dbCheck === "ok"
          ? "Healthy"
          : dbCheck === "error"
            ? "Unhealthy"
            : "Unavailable",
      details: "GET /api/v1/ready database check",
      errorSummary:
        readinessIsError || dbCheck === "error"
          ? "Database readiness check failed."
          : undefined,
      lastCheckedAt: readinessUpdatedAt || null,
      icon: Database,
    },
    {
      name: "Redis",
      state: readinessIsError
        ? "unhealthy"
        : redisCheck === "ok"
          ? "healthy"
          : redisCheck === "error"
            ? "unhealthy"
            : "unavailable",
      badgeText: readinessIsError
        ? "Unhealthy"
        : redisCheck === "ok"
          ? "Healthy"
          : redisCheck === "error"
            ? "Unhealthy"
            : "Unavailable",
      details: "GET /api/v1/ready Redis check",
      errorSummary:
        readinessIsError || redisCheck === "error"
          ? "Redis readiness check failed."
          : undefined,
      lastCheckedAt: readinessUpdatedAt || null,
      icon: Activity,
    },
    {
      name: "AI Provider (Groq)",
      state: aiIsError
        ? "unhealthy"
        : aiData?.available
          ? "configured"
          : "unavailable",
      badgeText: aiIsError
        ? "Error"
        : aiData?.available
          ? "Configured (No Live Probe)"
          : "Not Configured",
      details: "GET /api/v1/ai/status reports configuration only, not live latency",
      errorSummary: aiIsError ? "Unable to query /api/v1/ai/status." : undefined,
      lastCheckedAt: aiUpdatedAt || null,
      icon: Bot,
    },
    {
      name: "Celery Workers",
      state: "unavailable",
      badgeText: "Monitoring Unavailable",
      details: "No backend worker health endpoint exposed",
      lastCheckedAt: null,
      icon: Cpu,
    },
    {
      name: "Agent Orchestration Service",
      state: "unavailable",
      badgeText: "Monitoring Unavailable",
      details: "No LangGraph runtime health endpoint exposed",
      lastCheckedAt: null,
      icon: Layers,
    },
    {
      name: "Vector Search Service",
      state: "unavailable",
      badgeText: "Monitoring Unavailable",
      details: "No vector database health endpoint exposed",
      lastCheckedAt: null,
      icon: Database,
    },
    {
      name: "Embedding Service",
      state: "unavailable",
      badgeText: "Monitoring Unavailable",
      details: "No embedding service health endpoint exposed",
      lastCheckedAt: null,
      icon: Sparkles,
    },
  ];

  return (
    <section aria-label="System health components">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {components.map((comp) => {
          const Icon = comp.icon;
          return (
            <Card key={comp.name}>
              <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                <CardTitle className="text-sm font-medium text-foreground">
                  {comp.name}
                </CardTitle>
                <Icon className="h-4 w-4 text-accent" aria-hidden="true" />
              </CardHeader>
              <CardContent className="space-y-2">
                {isLoading ? (
                  <Skeleton className="h-6 w-28" />
                ) : (
                  <Badge variant={getBadgeVariant(comp.state)} className="gap-1">
                    <StateIcon state={comp.state} />
                    <span>{comp.badgeText}</span>
                  </Badge>
                )}
                <p className="text-xs text-muted-foreground">{comp.details}</p>
                {comp.errorSummary ? (
                  <p className="text-xs font-medium text-destructive">
                    {comp.errorSummary}
                  </p>
                ) : null}
                <p className="text-[11px] text-muted-foreground">
                  Last checked:{" "}
                  {comp.lastCheckedAt ? formatDateTime(comp.lastCheckedAt) : "—"}
                </p>
              </CardContent>
            </Card>
          );
        })}
      </div>
    </section>
  );
}
