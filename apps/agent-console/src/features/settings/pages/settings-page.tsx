import * as React from "react";
import { Link } from "react-router-dom";
import { Cpu, RefreshCw } from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  useAiStatus,
  useHealthStatus,
  useReadinessStatus,
} from "@/features/dashboard/hooks/use-console-status";
import { OperationalSettingsCard } from "@/features/settings/components/operational-settings-card";
import { ProviderInfrastructureCard } from "@/features/settings/components/provider-infrastructure-card";
import { SystemActivityCard } from "@/features/settings/components/system-activity-card";
import { SystemHealthGrid } from "@/features/settings/components/system-health-grid";

export function SettingsPage(): React.JSX.Element {
  const health = useHealthStatus();
  const readiness = useReadinessStatus();
  const aiStatus = useAiStatus();

  const isRefreshing =
    health.isFetching || readiness.isFetching || aiStatus.isFetching;

  const handleRefreshAll = (): void => {
    void health.refetch();
    void readiness.refetch();
    void aiStatus.refetch();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 border-b border-border pb-6 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
            Settings &amp; System Health
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Monitor backend infrastructure readiness, AI provider configuration, and
            operational controls.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button asChild variant="outline" size="sm">
            <Link to="/agents">
              <Cpu className="h-4 w-4" aria-hidden="true" />
              <span>Agent Registry</span>
            </Link>
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={handleRefreshAll}
            disabled={isRefreshing}
          >
            <RefreshCw
              className={isRefreshing ? "h-4 w-4 animate-spin" : "h-4 w-4"}
              aria-hidden="true"
            />
            <span>Refresh Health Checks</span>
          </Button>
        </div>
      </div>

      <SystemHealthGrid
        healthData={health.data}
        healthIsLoading={health.isLoading}
        healthIsError={health.isError}
        healthUpdatedAt={health.dataUpdatedAt}
        readinessData={readiness.data}
        readinessIsLoading={readiness.isLoading}
        readinessIsError={readiness.isError}
        readinessUpdatedAt={readiness.dataUpdatedAt}
        aiData={aiStatus.data}
        aiIsLoading={aiStatus.isLoading}
        aiIsError={aiStatus.isError}
        aiUpdatedAt={aiStatus.dataUpdatedAt}
      />

      <div className="grid gap-6 lg:grid-cols-2">
        <ProviderInfrastructureCard
          aiData={aiStatus.data}
          isLoading={aiStatus.isLoading}
          isError={aiStatus.isError}
          updatedAt={aiStatus.dataUpdatedAt}
        />
        <OperationalSettingsCard />
      </div>

      <SystemActivityCard />
    </div>
  );
}
