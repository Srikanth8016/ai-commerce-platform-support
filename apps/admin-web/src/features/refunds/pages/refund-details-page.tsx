import * as React from "react";
import { Link, useParams } from "react-router-dom";
import { AlertCircle, ArrowLeft, History, Info } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/features/auth/hooks/use-auth";
import { PaymentStatusBadge } from "@/features/payments/components/payment-status-badge";
import {
  useAdminRefundDetail,
  useAdminRefundTransactions,
} from "@/features/refunds/hooks/use-refunds";
import { formatCurrency, formatDateTime } from "@/lib/utils";

export function RefundDetailsPage(): React.JSX.Element {
  const { refundId = "" } = useParams<{ refundId: string }>();
  const { hasPermission } = useAuth();

  const canReadOrders = hasPermission("orders:read");
  const canReadPayments = hasPermission("payments:read");

  const refundQuery = useAdminRefundDetail(refundId);
  const txQuery = useAdminRefundTransactions(refundId);
  const refund = refundQuery.data;
  const transactions = txQuery.data ?? refund?.transactions ?? [];

  return (
    <div className="space-y-6">
      <div>
        <Button asChild variant="ghost" size="sm" className="-ml-2 mb-2">
          <Link to="/refunds">
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>Back to Refunds</span>
          </Link>
        </Button>
      </div>

      {refundQuery.isLoading ? (
        <div className="space-y-4">
          <Skeleton className="h-10 w-64" />
          <Skeleton className="h-48 w-full" />
        </div>
      ) : refundQuery.isError || !refund ? (
        <div className="flex items-center gap-2 rounded-xl border border-destructive/30 bg-red-50/60 p-4 text-sm text-destructive">
          <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>Refund not found or failed to load.</span>
        </div>
      ) : (
        <>
          <div className="flex flex-col gap-3 border-b border-border pb-6 sm:flex-row sm:items-center sm:justify-between">
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="text-2xl font-bold tracking-tight text-foreground">
                  {refund.refund_number}
                </h1>
                <PaymentStatusBadge status={refund.status} />
              </div>
              <p className="text-xs text-muted-foreground">
                Requested: {formatDateTime(refund.requested_at)}
                {refund.processed_at
                  ? ` · Processed: ${formatDateTime(refund.processed_at)}`
                  : ""}
              </p>
            </div>

            <div className="text-left sm:text-right">
              <p className="text-xs text-muted-foreground">Refund Amount</p>
              <p className="text-2xl font-bold text-foreground">
                {formatCurrency(refund.amount, refund.currency)}
              </p>
            </div>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Refund Information</CardTitle>
                <CardDescription>Provider settlement and reason</CardDescription>
              </CardHeader>
              <CardContent className="space-y-2.5 text-sm">
                <div className="flex justify-between gap-2">
                  <span className="text-muted-foreground">Provider</span>
                  <span className="font-medium uppercase">{refund.provider}</span>
                </div>
                <div className="flex justify-between gap-2">
                  <span className="text-muted-foreground">Provider Refund ID</span>
                  <span className="font-mono text-xs">
                    {refund.provider_refund_id || "—"}
                  </span>
                </div>
                <div className="flex justify-between gap-2">
                  <span className="text-muted-foreground">Reason</span>
                  <span className="text-right text-foreground">{refund.reason}</span>
                </div>
                {refund.failure_code || refund.failure_message ? (
                  <div className="rounded-lg border border-destructive/30 bg-red-50/50 p-3 text-xs text-destructive">
                    Failure ({refund.failure_code ?? "error"}):{" "}
                    {refund.failure_message ?? "Refund failed"}
                  </div>
                ) : null}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-base">Related References</CardTitle>
                <CardDescription>Associated order, payment, and return</CardDescription>
              </CardHeader>
              <CardContent className="space-y-3 text-sm">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-muted-foreground">Order ID</span>
                  {canReadOrders ? (
                    <Link
                      to={`/orders/${refund.order_id}`}
                      className="font-mono text-xs text-accent hover:underline"
                    >
                      {refund.order_id}
                    </Link>
                  ) : (
                    <span className="font-mono text-xs">{refund.order_id}</span>
                  )}
                </div>

                <div className="flex items-center justify-between gap-2">
                  <span className="text-muted-foreground">Payment ID</span>
                  {canReadPayments ? (
                    <Link
                      to={`/payments/${refund.payment_id}`}
                      className="font-mono text-xs text-accent hover:underline"
                    >
                      {refund.payment_id}
                    </Link>
                  ) : (
                    <span className="font-mono text-xs">{refund.payment_id}</span>
                  )}
                </div>

                <div className="flex items-center justify-between gap-2">
                  <span className="text-muted-foreground">Return Request ID</span>
                  <span className="font-mono text-xs">
                    {refund.return_request_id || "—"}
                  </span>
                </div>

                <div className="flex items-start gap-2 rounded-lg border border-border bg-muted/30 p-3 text-xs text-muted-foreground">
                  <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-accent" aria-hidden="true" />
                  <span>
                    New refunds are issued through the inspected Return Request workflow (
                    <code className="rounded bg-muted px-1">
                      POST /api/v1/admin/returns/&#123;return_id&#125;/refund
                    </code>
                    ).
                  </span>
                </div>
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader>
              <div className="flex items-center gap-2">
                <History className="h-4 w-4 text-accent" aria-hidden="true" />
                <CardTitle className="text-base">Refund Transaction History</CardTitle>
              </div>
              <CardDescription>
                Append-only financial transactions for this refund
              </CardDescription>
            </CardHeader>
            <CardContent>
              {transactions.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  No refund transactions recorded yet.
                </p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full border-collapse text-left text-sm">
                    <thead>
                      <tr className="border-b border-border text-xs font-medium text-muted-foreground">
                        <th className="py-2 pr-4">Event Type</th>
                        <th className="py-2 pr-4">Status</th>
                        <th className="py-2 pr-4 text-right">Amount</th>
                        <th className="py-2 pr-4">Provider Reference</th>
                        <th className="py-2">Timestamp</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border">
                      {transactions.map((tx) => (
                        <tr key={tx.id}>
                          <td className="py-2.5 pr-4">
                            <Badge variant="secondary">
                              {tx.transaction_type.replace(/_/g, " ")}
                            </Badge>
                          </td>
                          <td className="py-2.5 pr-4 text-foreground">{tx.status}</td>
                          <td className="py-2.5 pr-4 text-right font-medium">
                            {formatCurrency(tx.amount, tx.currency)}
                          </td>
                          <td className="py-2.5 pr-4 font-mono text-xs text-muted-foreground">
                            {tx.provider_transaction_id || tx.provider_reference || "—"}
                          </td>
                          <td className="py-2.5 text-xs text-muted-foreground">
                            {formatDateTime(tx.created_at)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}
