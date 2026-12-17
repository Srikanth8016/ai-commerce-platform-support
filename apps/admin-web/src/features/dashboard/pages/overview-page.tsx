import * as React from "react";
import {
  AlertTriangle,
  Boxes,
  Clock,
  CreditCard,
  DollarSign,
  Info,
  RefreshCw,
  RotateCcw,
  Server,
  ShieldCheck,
  ShoppingCart,
  Users,
  XCircle,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/features/auth/hooks/use-auth";
import { DashboardKpiCard } from "@/features/dashboard/components/dashboard-kpi-card";
import { InventoryAlerts } from "@/features/dashboard/components/inventory-alerts";
import { OrderStatusChart } from "@/features/dashboard/components/order-status-chart";
import { RecentActivity } from "@/features/dashboard/components/recent-activity";
import { RecentOrdersTable } from "@/features/dashboard/components/recent-orders-table";
import { SalesChart } from "@/features/dashboard/components/sales-chart";
import {
  useInventorySummary,
  useLowStockAlerts,
  useOrderSummary,
  useOutOfStockAlerts,
  usePaymentReconciliation,
  useRecentOrders,
  useRefundSummary,
} from "@/features/dashboard/hooks/use-dashboard-overview";
import {
  useHealthStatus,
  useReadinessStatus,
  useVerifyAdminAccess,
} from "@/features/dashboard/hooks/use-system-status";
import { formatCurrency, formatDateTime, formatNumber } from "@/lib/utils";

export function OverviewPage(): React.JSX.Element {
  const { user, hasPermission } = useAuth();

  const canReadOrders = hasPermission("orders:read");
  const canReadInventory = hasPermission("inventory:read");
  const canReadRefunds = hasPermission("refunds:read");
  const canReconcilePayments = hasPermission("payments:reconcile");

  const health = useHealthStatus();
  const readiness = useReadinessStatus();
  const adminVerify = useVerifyAdminAccess();

  const orderSummary = useOrderSummary(canReadOrders);
  const recentOrders = useRecentOrders(canReadOrders, 8, 0);
  const inventorySummary = useInventorySummary(canReadInventory);
  const lowStock = useLowStockAlerts(canReadInventory, 1, 5);
  const outOfStock = useOutOfStockAlerts(canReadInventory, 1, 5);
  const refundSummary = useRefundSummary(canReadRefunds);
  const reconciliation = usePaymentReconciliation(canReconcilePayments, 30);

  const inferredOrderCurrency = React.useMemo(() => {
    return recentOrders.data?.items[0]?.currency ?? null;
  }, [recentOrders.data]);

  const lastUpdatedTimestamp = React.useMemo(() => {
    const timestamps = [
      orderSummary.dataUpdatedAt,
      recentOrders.dataUpdatedAt,
      inventorySummary.dataUpdatedAt,
      refundSummary.dataUpdatedAt,
      health.dataUpdatedAt,
    ].filter((ts) => ts > 0);
    if (timestamps.length === 0) {
      return null;
    }
    return Math.max(...timestamps);
  }, [
    orderSummary.dataUpdatedAt,
    recentOrders.dataUpdatedAt,
    inventorySummary.dataUpdatedAt,
    refundSummary.dataUpdatedAt,
    health.dataUpdatedAt,
  ]);

  const isRefreshing =
    orderSummary.isFetching ||
    recentOrders.isFetching ||
    inventorySummary.isFetching ||
    lowStock.isFetching ||
    outOfStock.isFetching ||
    refundSummary.isFetching ||
    health.isFetching ||
    readiness.isFetching;

  const handleRefreshAll = (): void => {
    void health.refetch();
    void readiness.refetch();
    if (canReadOrders) {
      void orderSummary.refetch();
      void recentOrders.refetch();
    }
    if (canReadInventory) {
      void inventorySummary.refetch();
      void lowStock.refetch();
      void outOfStock.refetch();
    }
    if (canReadRefunds) {
      void refundSummary.refetch();
    }
    if (canReconcilePayments) {
      void reconciliation.refetch();
    }
  };

  return (
    <div className="space-y-8">
      <div className="flex flex-col gap-4 border-b border-border pb-6 lg:flex-row lg:items-end lg:justify-between">
        <div className="space-y-1.5">
          <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
            Admin Overview
          </h1>
          <p className="text-sm text-muted-foreground">
            Welcome back, {user?.first_name} {user?.last_name}. Real-time operational metrics and
            system diagnostics.
          </p>
          <div className="flex flex-wrap items-center gap-2 pt-1 text-xs text-muted-foreground">
            <span className="inline-flex items-center gap-1 rounded-md border border-border bg-muted/40 px-2 py-1">
              <Info className="h-3.5 w-3.5 text-accent" aria-hidden="true" />
              <span>All-time totals (backend date-range filtering not yet supported)</span>
            </span>
            {lastUpdatedTimestamp ? (
              <span>Last updated: {formatDateTime(lastUpdatedTimestamp)}</span>
            ) : null}
          </div>
        </div>

        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={handleRefreshAll}
          disabled={isRefreshing}
          className="self-start lg:self-auto"
        >
          <RefreshCw
            className={isRefreshing ? "h-4 w-4 animate-spin" : "h-4 w-4"}
            aria-hidden="true"
          />
          <span>Refresh dashboard</span>
        </Button>
      </div>

      {/* Key Business Metrics */}
      <section aria-label="Key business metrics" className="space-y-3">
        <h2 className="text-sm font-semibold uppercase tracking-wider text-muted-foreground">
          Key Business Metrics
        </h2>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          <DashboardKpiCard
            title="Gross Order Revenue"
            icon={DollarSign}
            value={
              orderSummary.data
                ? formatCurrency(orderSummary.data.total_revenue, inferredOrderCurrency)
                : null
            }
            subtitle={
              inferredOrderCurrency
                ? `Currency: ${inferredOrderCurrency} (all-time gross)`
                : "All-time gross order total"
            }
            isLoading={canReadOrders && orderSummary.isLoading}
            isError={canReadOrders && orderSummary.isError}
            unavailableReason={!canReadOrders ? "Requires orders:read permission" : undefined}
          />

          <DashboardKpiCard
            title="Total Orders"
            icon={ShoppingCart}
            value={orderSummary.data ? formatNumber(orderSummary.data.total_orders) : null}
            subtitle="All recorded orders"
            isLoading={canReadOrders && orderSummary.isLoading}
            isError={canReadOrders && orderSummary.isError}
            unavailableReason={!canReadOrders ? "Requires orders:read permission" : undefined}
          />

          <DashboardKpiCard
            title="Pending Orders"
            icon={Clock}
            value={orderSummary.data ? formatNumber(orderSummary.data.pending_orders) : null}
            subtitle="Awaiting confirmation or processing"
            badgeText={
              orderSummary.data && orderSummary.data.pending_orders > 0
                ? "Action needed"
                : undefined
            }
            badgeVariant="warning"
            isLoading={canReadOrders && orderSummary.isLoading}
            isError={canReadOrders && orderSummary.isError}
            unavailableReason={!canReadOrders ? "Requires orders:read permission" : undefined}
          />

          <DashboardKpiCard
            title="Cancelled Orders"
            icon={XCircle}
            value={orderSummary.data ? formatNumber(orderSummary.data.cancelled_orders) : null}
            subtitle={
              orderSummary.data
                ? `${formatNumber(orderSummary.data.refund_required_orders)} requiring refund`
                : undefined
            }
            isLoading={canReadOrders && orderSummary.isLoading}
            isError={canReadOrders && orderSummary.isError}
            unavailableReason={!canReadOrders ? "Requires orders:read permission" : undefined}
          />

          <DashboardKpiCard
            title="Refund Requests"
            icon={RotateCcw}
            value={refundSummary.data ? formatNumber(refundSummary.data.total) : null}
            subtitle="Total refund records"
            isLoading={canReadRefunds && refundSummary.isLoading}
            isError={canReadRefunds && refundSummary.isError}
            unavailableReason={!canReadRefunds ? "Requires refunds:read permission" : undefined}
          />

          <DashboardKpiCard
            title="Available Inventory"
            icon={Boxes}
            value={
              inventorySummary.data
                ? formatNumber(inventorySummary.data.total_available)
                : null
            }
            subtitle={
              inventorySummary.data
                ? `${formatNumber(inventorySummary.data.low_stock_count)} low · ${formatNumber(inventorySummary.data.out_of_stock_count)} out of stock`
                : undefined
            }
            isLoading={canReadInventory && inventorySummary.isLoading}
            isError={canReadInventory && inventorySummary.isError}
            unavailableReason={
              !canReadInventory ? "Requires inventory:read permission" : undefined
            }
          />

          {canReconcilePayments ? (
            <DashboardKpiCard
              title="Payment Discrepancies"
              icon={CreditCard}
              value={
                reconciliation.data
                  ? formatNumber(reconciliation.data.total_discrepancies)
                  : null
              }
              subtitle={
                reconciliation.data
                  ? `${formatNumber(reconciliation.data.stale_pending_payments)} stale pending`
                  : undefined
              }
              badgeText={
                reconciliation.data && reconciliation.data.total_discrepancies > 0
                  ? "Review"
                  : "Clean"
              }
              badgeVariant={
                reconciliation.data && reconciliation.data.total_discrepancies > 0
                  ? "destructive"
                  : "success"
              }
              isLoading={reconciliation.isLoading}
              isError={reconciliation.isError}
            />
          ) : (
            <DashboardKpiCard
              title="Total Customers"
              icon={Users}
              value={null}
              unavailableReason="Backend customer summary endpoint unavailable"
            />
          )}

          {canReconcilePayments ? (
            <DashboardKpiCard
              title="Total Customers"
              icon={Users}
              value={null}
              unavailableReason="Backend customer summary endpoint unavailable"
            />
          ) : null}
        </div>
      </section>

      {/* Analytics Charts */}
      <section aria-label="Analytics charts" className="grid gap-6 lg:grid-cols-2">
        <OrderStatusChart
          items={orderSummary.data?.by_status ?? []}
          currency={inferredOrderCurrency}
          isLoading={canReadOrders && orderSummary.isLoading}
          isError={canReadOrders && orderSummary.isError}
          hasPermission={canReadOrders}
          onRetry={() => {
            void orderSummary.refetch();
          }}
        />
        <SalesChart />
      </section>

      {/* Recent Orders & Inventory Alerts */}
      <section aria-label="Operational tables and alerts" className="grid gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <RecentOrdersTable
            orders={recentOrders.data?.items ?? []}
            totalOrders={recentOrders.data?.total}
            isLoading={canReadOrders && recentOrders.isLoading}
            isError={canReadOrders && recentOrders.isError}
            hasPermission={canReadOrders}
            onRetry={() => {
              void recentOrders.refetch();
            }}
          />
        </div>

        <InventoryAlerts
          summary={inventorySummary.data}
          lowStockItems={lowStock.data?.items ?? []}
          outOfStockItems={outOfStock.data?.items ?? []}
          isLoading={
            canReadInventory &&
            (inventorySummary.isLoading || lowStock.isLoading || outOfStock.isLoading)
          }
          isError={
            canReadInventory &&
            (inventorySummary.isError || lowStock.isError || outOfStock.isError)
          }
          hasPermission={canReadInventory}
          onRetry={() => {
            void inventorySummary.refetch();
            void lowStock.refetch();
            void outOfStock.refetch();
          }}
        />
      </section>

      {/* Recent Activity & Operational Health */}
      <section aria-label="Activity and system status" className="grid gap-6 lg:grid-cols-2">
        <RecentActivity />

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-1">
          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="flex items-center gap-2 text-base">
                <Server className="h-4 w-4 text-accent" aria-hidden="true" />
                <span>API Liveness &amp; Readiness</span>
              </CardTitle>
              <CardDescription>GET /api/v1/health &amp; /api/v1/ready</CardDescription>
            </CardHeader>
            <CardContent className="flex flex-wrap gap-2">
              {health.isLoading ? (
                <Skeleton className="h-6 w-20" />
              ) : health.isError ? (
                <Badge variant="destructive">Unreachable</Badge>
              ) : (
                <Badge variant="success">Status: {health.data?.status ?? "ok"}</Badge>
              )}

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
                <ShieldCheck className="h-4 w-4 text-accent" aria-hidden="true" />
                <span>RBAC Authorization</span>
              </CardTitle>
              <CardDescription>Backend role &amp; permission verification</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2">
              {adminVerify.isLoading ? (
                <Skeleton className="h-6 w-28" />
              ) : adminVerify.isError ? (
                <div className="flex items-center gap-1.5 text-sm text-destructive">
                  <AlertTriangle className="h-4 w-4" aria-hidden="true" />
                  <span>Verification failed</span>
                </div>
              ) : (
                <Badge variant="success">Verified ({user?.roles.join(", ")})</Badge>
              )}
              <p className="text-xs text-muted-foreground">
                {user?.permissions.length ?? 0} active permissions granted
              </p>
            </CardContent>
          </Card>
        </div>
      </section>
    </div>
  );
}
