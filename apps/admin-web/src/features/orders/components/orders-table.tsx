import * as React from "react";
import { Link } from "react-router-dom";
import { Eye, ShoppingCart } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { OrderStatusBadge } from "@/features/orders/components/order-status-badge";
import type { AdminOrderResponse } from "@/features/orders/types/order.types";
import { formatCurrency, formatDate, formatDateTime } from "@/lib/utils";

interface OrdersTableProps {
  orders: AdminOrderResponse[];
  isLoading: boolean;
}

export function OrdersTable({
  orders,
  isLoading,
}: OrdersTableProps): React.JSX.Element {
  if (isLoading) {
    return (
      <div className="space-y-3" aria-label="Loading orders">
        <Skeleton className="h-14 w-full" />
        <Skeleton className="h-14 w-full" />
        <Skeleton className="h-14 w-full" />
      </div>
    );
  }

  if (orders.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-border bg-card py-12 text-center">
        <ShoppingCart
          className="mb-3 h-10 w-10 text-muted-foreground/60"
          aria-hidden="true"
        />
        <p className="text-base font-semibold text-foreground">No orders found</p>
        <p className="mt-1 text-sm text-muted-foreground">
          Adjust your search or status filters to view matching orders.
        </p>
      </div>
    );
  }

  return (
    <>
      {/* Mobile cards */}
      <div className="space-y-3 md:hidden">
        {orders.map((order) => (
          <div
            key={order.id}
            className="space-y-2.5 rounded-xl border border-border bg-card p-4 shadow-xs"
          >
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <p className="truncate font-semibold text-foreground">
                  {order.order_number}
                </p>
                <p className="truncate text-xs text-muted-foreground">
                  {order.shipping_address_snapshot?.full_name || "Customer"}
                </p>
              </div>
              <span className="font-semibold text-foreground">
                {formatCurrency(order.total_amount, order.currency)}
              </span>
            </div>

            <div className="flex flex-wrap items-center gap-1.5">
              <OrderStatusBadge status={order.status} />
              <OrderStatusBadge status={order.payment_status} />
              <OrderStatusBadge status={order.fulfillment_status} />
            </div>

            <div className="flex items-center justify-between border-t border-border pt-2.5 text-xs text-muted-foreground">
              <span>
                {order.items.length} item{order.items.length === 1 ? "" : "s"} ·{" "}
                {formatDate(order.created_at)}
              </span>
              <Button asChild variant="outline" size="sm">
                <Link to={`/orders/${order.id}`}>
                  <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>View</span>
                </Link>
              </Button>
            </div>
          </div>
        ))}
      </div>

      {/* Desktop table */}
      <div className="hidden overflow-x-auto rounded-xl border border-border bg-card md:block">
        <table className="w-full border-collapse text-left text-sm">
          <thead>
            <tr className="border-b border-border bg-muted/40 text-xs font-medium text-muted-foreground">
              <th className="px-4 py-3">Order</th>
              <th className="px-4 py-3">Customer</th>
              <th className="px-4 py-3">Items</th>
              <th className="px-4 py-3">Order Status</th>
              <th className="px-4 py-3">Payment</th>
              <th className="px-4 py-3">Fulfilment</th>
              <th className="px-4 py-3 text-right">Total</th>
              <th className="px-4 py-3">Updated</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {orders.map((order) => (
              <tr key={order.id} className="hover:bg-muted/30">
                <td className="px-4 py-3">
                  <Link
                    to={`/orders/${order.id}`}
                    className="font-medium text-foreground hover:text-accent hover:underline"
                  >
                    {order.order_number}
                  </Link>
                </td>
                <td className="px-4 py-3 text-muted-foreground">
                  {order.shipping_address_snapshot?.full_name || "Customer"}
                </td>
                <td className="px-4 py-3 text-muted-foreground">{order.items.length}</td>
                <td className="px-4 py-3">
                  <OrderStatusBadge status={order.status} />
                </td>
                <td className="px-4 py-3">
                  <OrderStatusBadge status={order.payment_status} />
                </td>
                <td className="px-4 py-3">
                  <OrderStatusBadge status={order.fulfillment_status} />
                </td>
                <td className="px-4 py-3 text-right font-medium text-foreground">
                  {formatCurrency(order.total_amount, order.currency)}
                </td>
                <td className="px-4 py-3 text-xs text-muted-foreground">
                  {formatDateTime(order.updated_at)}
                </td>
                <td className="px-4 py-3 text-right">
                  <Button asChild variant="outline" size="sm">
                    <Link to={`/orders/${order.id}`}>
                      <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>Details</span>
                    </Link>
                  </Button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
