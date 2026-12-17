import * as React from "react";
import { Link } from "react-router-dom";
import { Eye, RotateCcw } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { OrderStatusBadge } from "@/features/orders/components/order-status-badge";
import type { ReturnRequestResponse } from "@/features/returns/types/return.types";
import { formatDateTime } from "@/lib/utils";

interface ReturnsTableProps {
  returns: ReturnRequestResponse[];
  isLoading: boolean;
}

export function ReturnsTable({
  returns,
  isLoading,
}: ReturnsTableProps): React.JSX.Element {
  if (isLoading) {
    return (
      <div className="space-y-3" aria-label="Loading returns">
        <Skeleton className="h-14 w-full" />
        <Skeleton className="h-14 w-full" />
        <Skeleton className="h-14 w-full" />
      </div>
    );
  }

  if (returns.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-border bg-card py-12 text-center">
        <RotateCcw
          className="mb-3 h-10 w-10 text-muted-foreground/60"
          aria-hidden="true"
        />
        <p className="text-base font-semibold text-foreground">No return requests found</p>
        <p className="mt-1 text-sm text-muted-foreground">
          Adjust your filters or check another return status.
        </p>
      </div>
    );
  }

  return (
    <>
      {/* Mobile cards */}
      <div className="space-y-3 md:hidden">
        {returns.map((ret) => {
          const totalQty = ret.items.reduce((sum, item) => sum + item.quantity_requested, 0);
          return (
            <div
              key={ret.id}
              className="space-y-2.5 rounded-xl border border-border bg-card p-4 shadow-xs"
            >
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <p className="truncate font-semibold text-foreground">
                    {ret.return_number}
                  </p>
                  <p className="text-xs text-muted-foreground">
                    Reason: {ret.return_reason.replace(/_/g, " ")} · {totalQty} unit(s)
                  </p>
                </div>
                <OrderStatusBadge status={ret.status} />
              </div>

              <div className="flex items-center justify-between border-t border-border pt-2.5 text-xs text-muted-foreground">
                <span>{formatDateTime(ret.requested_at)}</span>
                <Button asChild variant="outline" size="sm">
                  <Link to={`/returns/${ret.id}`}>
                    <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>Inspect</span>
                  </Link>
                </Button>
              </div>
            </div>
          );
        })}
      </div>

      {/* Desktop table */}
      <div className="hidden overflow-x-auto rounded-xl border border-border bg-card md:block">
        <table className="w-full border-collapse text-left text-sm">
          <thead>
            <tr className="border-b border-border bg-muted/40 text-xs font-medium text-muted-foreground">
              <th className="px-4 py-3">Return #</th>
              <th className="px-4 py-3">Order</th>
              <th className="px-4 py-3">Reason</th>
              <th className="px-4 py-3 text-right">Qty</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Requested</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {returns.map((ret) => {
              const totalQty = ret.items.reduce(
                (sum, item) => sum + item.quantity_requested,
                0,
              );
              return (
                <tr key={ret.id} className="hover:bg-muted/30">
                  <td className="px-4 py-3 font-medium text-foreground">
                    {ret.return_number}
                  </td>
                  <td className="px-4 py-3 font-mono text-xs">
                    <Link
                      to={`/orders/${ret.order_id}`}
                      className="text-accent hover:underline"
                    >
                      {ret.order_id.slice(0, 8)}…
                    </Link>
                  </td>
                  <td className="px-4 py-3 text-muted-foreground">
                    {ret.return_reason.replace(/_/g, " ")}
                  </td>
                  <td className="px-4 py-3 text-right">{totalQty}</td>
                  <td className="px-4 py-3">
                    <OrderStatusBadge status={ret.status} />
                  </td>
                  <td className="px-4 py-3 text-xs text-muted-foreground">
                    {formatDateTime(ret.requested_at)}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <Button asChild variant="outline" size="sm">
                      <Link to={`/returns/${ret.id}`}>
                        <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                        <span>Manage</span>
                      </Link>
                    </Button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </>
  );
}
