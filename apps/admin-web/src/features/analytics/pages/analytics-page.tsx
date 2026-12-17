import * as React from "react";
import { Link } from "react-router-dom";
import {
  Boxes,
  DollarSign,
  Download,
  Info,
  MessageSquareText,
  ReceiptText,
  RefreshCw,
  RotateCcw,
  ShoppingCart,
  Star,
  Truck,
} from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  DistributionBarCard,
  type DistributionBarItem,
} from "@/features/analytics/components/distribution-bar-card";
import {
  useReturnCountSummary,
  useReviewSummary,
  useShipmentSummary,
} from "@/features/analytics/hooks/use-analytics";
import {
  buildAnalyticsSummaryCsv,
  downloadCsvFile,
  type AnalyticsCsvRow,
} from "@/features/analytics/utils/csv-export";
import { useAuth } from "@/features/auth/hooks/use-auth";
import { DashboardKpiCard } from "@/features/dashboard/components/dashboard-kpi-card";
import { OrderStatusChart } from "@/features/dashboard/components/order-status-chart";
import { SalesChart } from "@/features/dashboard/components/sales-chart";
import {
  useInventorySummary,
  useOrderSummary,
  useRecentOrders,
  useRefundSummary,
} from "@/features/dashboard/hooks/use-dashboard-overview";
import { formatCurrency, formatNumber } from "@/lib/utils";

const MISSING_ANALYTICS_APIS = [
  "Date-range filtering (start_date / end_date) and period-over-period comparisons",
  "Time-series revenue & order volume endpoints (daily/weekly/monthly)",
  "Product & category sales performance endpoints (best-selling products, revenue by category)",
  "Customer registration, new vs. returning, and retention cohort endpoints",
  "Support ticket analytics (volume by status/priority, resolution time, agent workload)",
];

export function AnalyticsPage(): React.JSX.Element {
  const { hasPermission } = useAuth();

  const canReadOrders = hasPermission("orders:read");
  const canReadInventory = hasPermission("inventory:read");
  const canReadShipping = hasPermission("shipping:read");
  const canReadReviews = hasPermission("reviews:read");
  const canReadReturns = hasPermission("returns:read");
  const canReadRefunds = hasPermission("refunds:read");

  const orderSummary = useOrderSummary(canReadOrders);
  const recentOrders = useRecentOrders(canReadOrders, 1, 0);
  const inventorySummary = useInventorySummary(canReadInventory);
  const shipmentSummary = useShipmentSummary(canReadShipping);
  const reviewSummary = useReviewSummary(canReadReviews);
  const returnCount = useReturnCountSummary(canReadReturns);
  const refundCount = useRefundSummary(canReadRefunds);

  const inferredCurrency = recentOrders.data?.items[0]?.currency ?? null;

  const shipmentItems: DistributionBarItem[] = React.useMemo(() => {
    return (shipmentSummary.data?.by_status ?? []).map((entry) => ({
      label: entry.status,
      count: entry.count,
      colorClass:
        entry.status === "delivered"
          ? "bg-emerald-500"
          : entry.status === "cancelled" || entry.status === "delivery_failed"
            ? "bg-rose-500"
            : "bg-sky-500",
    }));
  }, [shipmentSummary.data]);

  const reviewItems: DistributionBarItem[] = React.useMemo(() => {
    if (!reviewSummary.data) return [];
    return [
      {
        label: "approved",
        count: reviewSummary.data.approved_reviews,
        colorClass: "bg-emerald-500",
      },
      {
        label: "pending",
        count: reviewSummary.data.pending_reviews,
        colorClass: "bg-amber-500",
      },
      {
        label: "rejected",
        count: reviewSummary.data.rejected_reviews,
        colorClass: "bg-rose-500",
      },
      {
        label: "hidden",
        count: reviewSummary.data.hidden_reviews,
        colorClass: "bg-slate-500",
      },
    ];
  }, [reviewSummary.data]);

  const isRefreshing =
    orderSummary.isFetching ||
    inventorySummary.isFetching ||
    shipmentSummary.isFetching ||
    reviewSummary.isFetching ||
    returnCount.isFetching ||
    refundCount.isFetching;

  const handleRefreshAll = (): void => {
    if (canReadOrders) void orderSummary.refetch();
    if (canReadInventory) void inventorySummary.refetch();
    if (canReadShipping) void shipmentSummary.refetch();
    if (canReadReviews) void reviewSummary.refetch();
    if (canReadReturns) void returnCount.refetch();
    if (canReadRefunds) void refundCount.refetch();
  };

  const handleExportCsv = (): void => {
    const rows: AnalyticsCsvRow[] = [];
    if (canReadOrders && orderSummary.data) {
      rows.push(
        { section: "Orders", metric: "Total Orders", value: orderSummary.data.total_orders },
        {
          section: "Orders",
          metric: "Gross Order Revenue",
          value: orderSummary.data.total_revenue,
        },
        {
          section: "Orders",
          metric: "Pending Orders",
          value: orderSummary.data.pending_orders,
        },
        {
          section: "Orders",
          metric: "Cancelled Orders",
          value: orderSummary.data.cancelled_orders,
        },
      );
      for (const st of orderSummary.data.by_status) {
        rows.push({
          section: "Orders By Status",
          metric: st.status,
          value: st.count,
        });
      }
    }
    if (canReadInventory && inventorySummary.data) {
      rows.push(
        {
          section: "Inventory",
          metric: "Available Units",
          value: inventorySummary.data.total_available,
        },
        {
          section: "Inventory",
          metric: "Low Stock Count",
          value: inventorySummary.data.low_stock_count,
        },
        {
          section: "Inventory",
          metric: "Out of Stock Count",
          value: inventorySummary.data.out_of_stock_count,
        },
      );
    }
    if (canReadShipping && shipmentSummary.data) {
      rows.push({
        section: "Shipments",
        metric: "Total Shipments",
        value: shipmentSummary.data.total_shipments,
      });
    }
    if (canReadReviews && reviewSummary.data) {
      rows.push(
        {
          section: "Reviews",
          metric: "Total Reviews",
          value: reviewSummary.data.total_reviews,
        },
        {
          section: "Reviews",
          metric: "Average Rating",
          value: reviewSummary.data.average_rating,
        },
      );
    }

    if (rows.length === 0) {
      toast.error("No authorized analytics summary data available to export.");
      return;
    }

    const csv = buildAnalyticsSummaryCsv(rows);
    downloadCsvFile("admin-analytics-summary.csv", csv);
    toast.success("Exported aggregate analytics summary CSV.");
  };

  return (
    <div className="space-y-8">
      <div className="flex flex-col gap-4 border-b border-border pb-6 lg:flex-row lg:items-end lg:justify-between">
        <div className="space-y-1">
          <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
            Business Analytics
          </h1>
          <p className="text-sm text-muted-foreground">
            Cross-module operational totals aggregated from authorized backend summary
            endpoints.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={handleExportCsv}
          >
            <Download className="h-4 w-4" aria-hidden="true" />
            <span>Export Summary CSV</span>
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
            <span>Refresh</span>
          </Button>
        </div>
      </div>

      {/* Executive Summary Cards */}
      <section aria-label="Executive metrics" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <DashboardKpiCard
          title="Gross Order Revenue"
          icon={DollarSign}
          value={
            orderSummary.data
              ? formatCurrency(orderSummary.data.total_revenue, inferredCurrency)
              : null
          }
          subtitle="All-time gross order total"
          isLoading={canReadOrders && orderSummary.isLoading}
          isError={canReadOrders && orderSummary.isError}
          unavailableReason={!canReadOrders ? "Requires orders:read" : undefined}
        />

        <DashboardKpiCard
          title="Total Orders"
          icon={ShoppingCart}
          value={orderSummary.data ? formatNumber(orderSummary.data.total_orders) : null}
          subtitle={
            orderSummary.data
              ? `${formatNumber(orderSummary.data.pending_orders)} pending · ${formatNumber(orderSummary.data.cancelled_orders)} cancelled`
              : undefined
          }
          isLoading={canReadOrders && orderSummary.isLoading}
          isError={canReadOrders && orderSummary.isError}
          unavailableReason={!canReadOrders ? "Requires orders:read" : undefined}
        />

        <DashboardKpiCard
          title="Available Inventory"
          icon={Boxes}
          value={
            inventorySummary.data ? formatNumber(inventorySummary.data.total_available) : null
          }
          subtitle={
            inventorySummary.data
              ? `${formatNumber(inventorySummary.data.low_stock_count)} low · ${formatNumber(inventorySummary.data.out_of_stock_count)} out of stock`
              : undefined
          }
          isLoading={canReadInventory && inventorySummary.isLoading}
          isError={canReadInventory && inventorySummary.isError}
          unavailableReason={!canReadInventory ? "Requires inventory:read" : undefined}
        />

        <DashboardKpiCard
          title="Total Shipments"
          icon={Truck}
          value={
            shipmentSummary.data ? formatNumber(shipmentSummary.data.total_shipments) : null
          }
          subtitle="Fulfilment shipments tracked"
          isLoading={canReadShipping && shipmentSummary.isLoading}
          isError={canReadShipping && shipmentSummary.isError}
          unavailableReason={!canReadShipping ? "Requires shipping:read" : undefined}
        />

        <DashboardKpiCard
          title="Return Requests"
          icon={RotateCcw}
          value={returnCount.data ? formatNumber(returnCount.data.total) : null}
          subtitle="Total return requests"
          isLoading={canReadReturns && returnCount.isLoading}
          isError={canReadReturns && returnCount.isError}
          unavailableReason={!canReadReturns ? "Requires returns:read" : undefined}
        />

        <DashboardKpiCard
          title="Refund Records"
          icon={ReceiptText}
          value={refundCount.data ? formatNumber(refundCount.data.total) : null}
          subtitle="Total financial refunds"
          isLoading={canReadRefunds && refundCount.isLoading}
          isError={canReadRefunds && refundCount.isError}
          unavailableReason={!canReadRefunds ? "Requires refunds:read" : undefined}
        />

        <DashboardKpiCard
          title="Product Reviews"
          icon={MessageSquareText}
          value={reviewSummary.data ? formatNumber(reviewSummary.data.total_reviews) : null}
          subtitle={
            reviewSummary.data
              ? `${formatNumber(reviewSummary.data.pending_reviews)} pending · ${formatNumber(reviewSummary.data.pending_reports)} reports`
              : undefined
          }
          isLoading={canReadReviews && reviewSummary.isLoading}
          isError={canReadReviews && reviewSummary.isError}
          unavailableReason={!canReadReviews ? "Requires reviews:read" : undefined}
        />

        <DashboardKpiCard
          title="Average Review Rating"
          icon={Star}
          value={
            reviewSummary.data
              ? `${Number(reviewSummary.data.average_rating).toFixed(2)} / 5`
              : null
          }
          subtitle="SQL-computed across reviews"
          isLoading={canReadReviews && reviewSummary.isLoading}
          isError={canReadReviews && reviewSummary.isError}
          unavailableReason={!canReadReviews ? "Requires reviews:read" : undefined}
        />
      </section>

      {/* Distribution Charts */}
      <section aria-label="Analytics distributions" className="grid gap-6 lg:grid-cols-2">
        <OrderStatusChart
          items={orderSummary.data?.by_status ?? []}
          currency={inferredCurrency}
          isLoading={canReadOrders && orderSummary.isLoading}
          isError={canReadOrders && orderSummary.isError}
          hasPermission={canReadOrders}
          onRetry={() => void orderSummary.refetch()}
        />

        <DistributionBarCard
          title="Shipments by Status"
          description="Live fulfilment breakdown from GET /api/v1/admin/shipments/summary"
          items={shipmentItems}
          totalCount={shipmentSummary.data?.total_shipments}
          isLoading={canReadShipping && shipmentSummary.isLoading}
          isError={canReadShipping && shipmentSummary.isError}
          hasPermission={canReadShipping}
          requiredPermissionLabel="shipping:read"
          emptyMessage="No shipment data available"
          onRetry={() => void shipmentSummary.refetch()}
        />

        <DistributionBarCard
          title="Reviews Moderation Queue"
          description="Live counts from GET /api/v1/admin/reviews/summary"
          items={reviewItems}
          totalCount={reviewSummary.data?.total_reviews}
          isLoading={canReadReviews && reviewSummary.isLoading}
          isError={canReadReviews && reviewSummary.isError}
          hasPermission={canReadReviews}
          requiredPermissionLabel="reviews:read"
          emptyMessage="No review moderation data available"
          onRetry={() => void reviewSummary.refetch()}
        />

        <SalesChart />
      </section>

      {/* Missing Backend Analytics Capabilities */}
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Info className="h-4 w-4 text-accent" aria-hidden="true" />
              <CardTitle className="text-base">
                Additional Analytics Capabilities (Backend Pending)
              </CardTitle>
            </div>
            <Button asChild variant="outline" size="sm">
              <Link to="/ai-insights">Open AI Insights</Link>
            </Button>
          </div>
          <CardDescription>
            Capabilities intentionally omitted rather than calculated from partial frontend
            slices
          </CardDescription>
        </CardHeader>
        <CardContent>
          <ul className="list-disc space-y-1 pl-5 text-xs text-muted-foreground">
            {MISSING_ANALYTICS_APIS.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </CardContent>
      </Card>
    </div>
  );
}
