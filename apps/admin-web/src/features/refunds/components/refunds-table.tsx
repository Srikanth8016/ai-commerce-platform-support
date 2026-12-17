import * as React from "react";
import { Link } from "react-router-dom";
import { Eye, RotateCcw } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { PaymentStatusBadge } from "@/features/payments/components/payment-status-badge";
import type { RefundResponse } from "@/features/refunds/types/refund.types";
import { formatCurrency, formatDateTime } from "@/lib/utils";

interface RefundsTableProps {
  refunds: RefundResponse[];
  isLoading: boolean;
}

export function RefundsTable({
  refunds,
  isLoading,
}: RefundsTableProps): React.JSX.Element {
  if (isLoading) {
    return (
      <div className="space-y-3" aria-label="Loading refunds">
        <Skeleton className="h-14 w-full" />
        <Skeleton className="h-14 w-full" />
        <Skeleton className="h-14 w-full" />
      </div>
    );
  }

  if (refunds.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-border bg-card py-12 text-center">
        <RotateCcw
          className="mb-3 h-10 w-10 text-muted-foreground/60"
          aria-hidden="true"
        />
        <p className="text-base font-semibold text-foreground">No refunds found</p>
        <p className="mt-1 text-sm text-muted-foreground">
          Adjust your filters or check another refund status.
        </p>
      </div>
    );
  }

  return (
    <>
      {/* Mobile cards */}
      <div className="space-y-3 md:hidden">
        {refunds.map((refund) => (
          <div
            key={refund.id}
            className="space-y-2.5 rounded-xl border border-border bg-card p-4 shadow-xs"
          >
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <p className="truncate font-semibold text-foreground">
                  {refund.refund_number}
                </p>
                <p className="truncate text-xs text-muted-foreground">{refund.reason}</p>
              </div>
              <span className="font-semibold text-foreground">
                {formatCurrency(refund.amount, refund.currency)}
              </span>
            </div>

            <div className="flex flex-wrap items-center gap-1.5">
              <PaymentStatusBadge status={refund.status} />
            </div>

            <div className="flex items-center justify-between border-t border-border pt-2.5 text-xs text-muted-foreground">
              <span>{formatDateTime(refund.requested_at)}</span>
              <Button asChild variant="outline" size="sm">
                <Link to={`/refunds/${refund.id}`}>
                  <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Details</span>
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
              <th className="px-4 py-3">Refund #</th>
              <th className="px-4 py-3">Order</th>
              <th className="px-4 py-3">Payment</th>
              <th className="px-4 py-3">Reason</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3 text-right">Amount</th>
              <th className="px-4 py-3">Requested</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {refunds.map((refund) => (
              <tr key={refund.id} className="hover:bg-muted/30">
                <td className="px-4 py-3 font-medium text-foreground">
                  {refund.refund_number}
                </td>
                <td className="px-4 py-3 font-mono text-xs">
                  <Link
                    to={`/orders/${refund.order_id}`}
                    className="text-accent hover:underline"
                  >
                    {refund.order_id.slice(0, 8)}…
                  </Link>
                </td>
                <td className="px-4 py-3 font-mono text-xs">
                  <Link
                    to={`/payments/${refund.payment_id}`}
                    className="text-accent hover:underline"
                  >
                    {refund.payment_id.slice(0, 8)}…
                  </Link>
                </td>
                <td className="px-4 py-3 text-muted-foreground">{refund.reason}</td>
                <td className="px-4 py-3">
                  <PaymentStatusBadge status={refund.status} />
                </td>
                <td className="px-4 py-3 text-right font-medium text-foreground">
                  {formatCurrency(refund.amount, refund.currency)}
                </td>
                <td className="px-4 py-3 text-xs text-muted-foreground">
                  {formatDateTime(refund.requested_at)}
                </td>
                <td className="px-4 py-3 text-right">
                  <Button asChild variant="outline" size="sm">
                    <Link to={`/refunds/${refund.id}`}>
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
