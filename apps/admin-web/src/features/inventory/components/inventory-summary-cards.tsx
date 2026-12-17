import * as React from "react";
import { AlertTriangle, Boxes, Lock, PackageCheck, XCircle } from "lucide-react";

import { DashboardKpiCard } from "@/features/dashboard/components/dashboard-kpi-card";
import type { InventorySummaryResponse } from "@/features/inventory/types/inventory.types";
import { formatNumber } from "@/lib/utils";

interface InventorySummaryCardsProps {
  summary?: InventorySummaryResponse;
  isLoading: boolean;
  isError: boolean;
}

export function InventorySummaryCards({
  summary,
  isLoading,
  isError,
}: InventorySummaryCardsProps): React.JSX.Element {
  return (
    <section
      aria-label="Inventory summary"
      className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5"
    >
      <DashboardKpiCard
        title="Tracked Records"
        icon={Boxes}
        value={summary ? formatNumber(summary.total_records) : null}
        subtitle="Warehouse SKU records"
        isLoading={isLoading}
        isError={isError}
      />
      <DashboardKpiCard
        title="Available Stock"
        icon={PackageCheck}
        value={summary ? formatNumber(summary.total_available) : null}
        subtitle={
          summary ? `${formatNumber(summary.total_on_hand)} on hand` : undefined
        }
        isLoading={isLoading}
        isError={isError}
      />
      <DashboardKpiCard
        title="Reserved Units"
        icon={Lock}
        value={summary ? formatNumber(summary.total_reserved) : null}
        subtitle="Held for active orders"
        isLoading={isLoading}
        isError={isError}
      />
      <DashboardKpiCard
        title="Low Stock"
        icon={AlertTriangle}
        value={summary ? formatNumber(summary.low_stock_count) : null}
        subtitle="At or below reorder level"
        badgeText={summary && summary.low_stock_count > 0 ? "Monitor" : undefined}
        badgeVariant="warning"
        isLoading={isLoading}
        isError={isError}
      />
      <DashboardKpiCard
        title="Out of Stock"
        icon={XCircle}
        value={summary ? formatNumber(summary.out_of_stock_count) : null}
        subtitle="Zero available units"
        badgeText={summary && summary.out_of_stock_count > 0 ? "Critical" : undefined}
        badgeVariant="destructive"
        isLoading={isLoading}
        isError={isError}
      />
    </section>
  );
}
