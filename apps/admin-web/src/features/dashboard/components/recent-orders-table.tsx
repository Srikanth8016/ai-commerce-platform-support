import * as React from "react";
import { Link } from "react-router-dom";
import { AlertCircle, RefreshCw, ShoppingCart } from "lucide-react";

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
import type { AdminOrderItem } from "@/features/dashboard/types/dashboard.types";
import { formatCurrency, formatDate } from "@/lib/utils";

interface RecentOrdersTableProps {
  orders: AdminOrderItem[];
  totalOrders?: number;
  isLoading: boolean;
  isError: boolean;
  hasPermission: boolean;
  onRetry?: () => void;
}

function getOrderStatusVariant(
  status: string,
): "default" | "secondary" | "success" | "warning" | "destructive" {
  switch (status.toLowerCase()) {
    case "delivered":
    case "confirmed":
      return "success";
    case "pending":
    case "processing":
      return "warning";
    case "cancelled":
    case "refunded":
      return "destructive";
    default:
      return "secondary";
  }
}

function getPaymentStatusVariant(
  status: string,
): "default" | "secondary" | "success" | "warning" | "destructive" {
  switch (status.toLowerCase()) {
    case "paid":
    case "captured":
      return "success";
    case "pending":
    case "authorized":
      return "warning";
    case "failed":
    case "refunded":
      return "destructive";
    default:
      return "secondary";
  }
}

export function RecentOrdersTable({
  orders,
  totalOrders,
  isLoading,
  isError,
  hasPermission,
  onRetry,
}: RecentOrdersTableProps): React.JSX.Element {
  return (
    <Card className="min-w-0">
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <ShoppingCart className="h-4 w-4 text-accent" aria-hidden="true" />
            <CardTitle className="text-base">Recent Orders</CardTitle>
          </div>
          {!isLoading && !isError && hasPermission && typeof totalOrders === "number" ? (
            <Badge variant="secondary">Showing {orders.length} of {totalOrders}</Badge>
          ) : null}
        </div>
        <CardDescription>
          Latest orders from GET /api/v1/admin/orders
        </CardDescription>
      </CardHeader>

      <CardContent>
        {!hasPermission ? (
          <p className="text-sm text-muted-foreground">
            Requires <code className="rounded bg-muted px-1 py-0.5 text-xs">orders:read</code>{" "}
            permission to view recent orders.
          </p>
        ) : isLoading ? (
          <div className="space-y-3" aria-label="Loading recent orders">
            <Skeleton className="h-10 w-full" />
            <Skeleton className="h-10 w-full" />
            <Skeleton className="h-10 w-full" />
          </div>
        ) : isError ? (
          <div className="flex flex-col items-start gap-3 rounded-lg border border-destructive/30 bg-red-50/60 p-4 text-sm text-destructive">
            <div className="flex items-center gap-2">
              <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>Failed to load recent orders.</span>
            </div>
            {onRetry ? (
              <Button type="button" variant="outline" size="sm" onClick={onRetry}>
                <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Retry</span>
              </Button>
            ) : null}
          </div>
        ) : orders.length === 0 ? (
          <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-border py-8 text-center">
            <ShoppingCart className="mb-2 h-8 w-8 text-muted-foreground/60" aria-hidden="true" />
            <p className="text-sm font-medium text-foreground">No orders found</p>
            <p className="mt-1 text-xs text-muted-foreground">
              Customer orders will appear here once placed.
            </p>
          </div>
        ) : (
          <>
            {/* Mobile cards */}
            <div className="space-y-3 md:hidden">
              {orders.map((order) => (
                <div
                  key={order.id}
                  className="space-y-2 rounded-lg border border-border p-3 text-sm"
                >
                  <div className="flex items-center justify-between gap-2">
                    <Link
                      to={`/orders/${order.id}`}
                      className="font-semibold text-foreground hover:text-accent hover:underline"
                    >
                      {order.order_number}
                    </Link>
                    <span className="font-semibold text-foreground">
                      {formatCurrency(order.total_amount, order.currency)}
                    </span>
                  </div>
                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
                    <span>
                      {order.shipping_address_snapshot?.full_name || "Customer"}
                    </span>
                    <span>{formatDate(order.created_at)}</span>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant={getOrderStatusVariant(order.status)}>
                      {order.status}
                    </Badge>
                    <Badge variant={getPaymentStatusVariant(order.payment_status)}>
                      Payment: {order.payment_status}
                    </Badge>
                  </div>
                </div>
              ))}
            </div>

            {/* Desktop table */}
            <div className="hidden overflow-x-auto md:block">
              <table className="w-full border-collapse text-left text-sm">
                <thead>
                  <tr className="border-b border-border text-xs font-medium text-muted-foreground">
                    <th className="py-2.5 pr-4">Order</th>
                    <th className="py-2.5 pr-4">Customer</th>
                    <th className="py-2.5 pr-4">Date</th>
                    <th className="py-2.5 pr-4">Order Status</th>
                    <th className="py-2.5 pr-4">Payment</th>
                    <th className="py-2.5 text-right">Total</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {orders.map((order) => (
                    <tr key={order.id} className="hover:bg-muted/40">
                      <td className="py-3 pr-4 font-medium text-foreground">
                        <Link
                          to={`/orders/${order.id}`}
                          className="hover:text-accent hover:underline"
                        >
                          {order.order_number}
                        </Link>
                      </td>
                      <td className="py-3 pr-4 text-muted-foreground">
                        {order.shipping_address_snapshot?.full_name || "Customer"}
                      </td>
                      <td className="py-3 pr-4 text-muted-foreground">
                        {formatDate(order.created_at)}
                      </td>
                      <td className="py-3 pr-4">
                        <Badge variant={getOrderStatusVariant(order.status)}>
                          {order.status}
                        </Badge>
                      </td>
                      <td className="py-3 pr-4">
                        <Badge variant={getPaymentStatusVariant(order.payment_status)}>
                          {order.payment_status}
                        </Badge>
                      </td>
                      <td className="py-3 text-right font-medium text-foreground">
                        {formatCurrency(order.total_amount, order.currency)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </CardContent>
    </Card>
  );
}
