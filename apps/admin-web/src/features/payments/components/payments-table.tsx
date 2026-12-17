import * as React from "react";
import { Link } from "react-router-dom";
import { CreditCard, Eye } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { PaymentStatusBadge } from "@/features/payments/components/payment-status-badge";
import type { PaymentResponse } from "@/features/payments/types/payment.types";
import { formatCurrency, formatDateTime } from "@/lib/utils";

interface PaymentsTableProps {
  payments: PaymentResponse[];
  isLoading: boolean;
}

export function PaymentsTable({
  payments,
  isLoading,
}: PaymentsTableProps): React.JSX.Element {
  if (isLoading) {
    return (
      <div className="space-y-3" aria-label="Loading payments">
        <Skeleton className="h-14 w-full" />
        <Skeleton className="h-14 w-full" />
        <Skeleton className="h-14 w-full" />
      </div>
    );
  }

  if (payments.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-border bg-card py-12 text-center">
        <CreditCard
          className="mb-3 h-10 w-10 text-muted-foreground/60"
          aria-hidden="true"
        />
        <p className="text-base font-semibold text-foreground">No payments found</p>
        <p className="mt-1 text-sm text-muted-foreground">
          Adjust your filters or check another payment status.
        </p>
      </div>
    );
  }

  return (
    <>
      {/* Mobile cards */}
      <div className="space-y-3 md:hidden">
        {payments.map((payment) => (
          <div
            key={payment.id}
            className="space-y-2.5 rounded-xl border border-border bg-card p-4 shadow-xs"
          >
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <p className="truncate font-mono text-xs font-semibold text-foreground">
                  {payment.id}
                </p>
                <p className="text-xs text-muted-foreground">
                  {payment.provider} · {payment.payment_method_type}
                </p>
              </div>
              <span className="font-semibold text-foreground">
                {formatCurrency(payment.amount, payment.currency)}
              </span>
            </div>

            <div className="flex flex-wrap items-center gap-1.5">
              <PaymentStatusBadge status={payment.status} />
              {Number(payment.refunded_amount) > 0 ? (
                <Badge variant="secondary">
                  Refunded: {formatCurrency(payment.refunded_amount, payment.currency)}
                </Badge>
              ) : null}
            </div>

            <div className="flex items-center justify-between border-t border-border pt-2.5 text-xs text-muted-foreground">
              <span>{formatDateTime(payment.created_at)}</span>
              <Button asChild variant="outline" size="sm">
                <Link to={`/payments/${payment.id}`}>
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
              <th className="px-4 py-3">Payment ID</th>
              <th className="px-4 py-3">Order</th>
              <th className="px-4 py-3">Provider / Method</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3 text-right">Amount</th>
              <th className="px-4 py-3 text-right">Refunded</th>
              <th className="px-4 py-3">Created</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {payments.map((payment) => (
              <tr key={payment.id} className="hover:bg-muted/30">
                <td className="px-4 py-3 font-mono text-xs text-foreground">
                  {payment.id.slice(0, 8)}…
                </td>
                <td className="px-4 py-3 font-mono text-xs">
                  <Link
                    to={`/orders/${payment.order_id}`}
                    className="text-accent hover:underline"
                  >
                    {payment.order_id.slice(0, 8)}…
                  </Link>
                </td>
                <td className="px-4 py-3 text-muted-foreground">
                  <span className="uppercase">{payment.provider}</span> ·{" "}
                  {payment.payment_method_type}
                </td>
                <td className="px-4 py-3">
                  <PaymentStatusBadge status={payment.status} />
                </td>
                <td className="px-4 py-3 text-right font-medium text-foreground">
                  {formatCurrency(payment.amount, payment.currency)}
                </td>
                <td className="px-4 py-3 text-right text-muted-foreground">
                  {formatCurrency(payment.refunded_amount, payment.currency)}
                </td>
                <td className="px-4 py-3 text-xs text-muted-foreground">
                  {formatDateTime(payment.created_at)}
                </td>
                <td className="px-4 py-3 text-right">
                  <Button asChild variant="outline" size="sm">
                    <Link to={`/payments/${payment.id}`}>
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
