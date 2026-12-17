import * as React from "react";
import { Link, useParams } from "react-router-dom";
import { AlertCircle, ArrowLeft, History } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/features/auth/hooks/use-auth";
import { PaymentStatusBadge } from "@/features/payments/components/payment-status-badge";
import {
  useAdminPaymentDetail,
  useAdminPaymentTransactions,
} from "@/features/payments/hooks/use-payments";
import { formatCurrency, formatDateTime } from "@/lib/utils";

export function PaymentDetailsPage(): React.JSX.Element {
  const { paymentId = "" } = useParams<{ paymentId: string }>();
  const { hasPermission } = useAuth();

  const canReadOrders = hasPermission("orders:read");
  const canManageUsers = hasPermission("admin:users:manage");

  const paymentQuery = useAdminPaymentDetail(paymentId);
  const txQuery = useAdminPaymentTransactions(paymentId);
  const payment = paymentQuery.data;
  const transactions = txQuery.data ?? payment?.transactions ?? [];

  return (
    <div className="space-y-6">
      <div>
        <Button asChild variant="ghost" size="sm" className="-ml-2 mb-2">
          <Link to="/payments">
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>Back to Payments</span>
          </Link>
        </Button>
      </div>

      {paymentQuery.isLoading ? (
        <div className="space-y-4">
          <Skeleton className="h-10 w-64" />
          <Skeleton className="h-48 w-full" />
        </div>
      ) : paymentQuery.isError || !payment ? (
        <div className="flex items-center gap-2 rounded-xl border border-destructive/30 bg-red-50/60 p-4 text-sm text-destructive">
          <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>Payment not found or failed to load.</span>
        </div>
      ) : (
        <>
          <div className="flex flex-col gap-3 border-b border-border pb-6 sm:flex-row sm:items-center sm:justify-between">
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="font-mono text-xl font-bold tracking-tight text-foreground sm:text-2xl">
                  Payment {payment.id}
                </h1>
                <PaymentStatusBadge status={payment.status} />
              </div>
              <p className="text-xs text-muted-foreground">
                Created: {formatDateTime(payment.created_at)} · Updated:{" "}
                {formatDateTime(payment.updated_at)}
              </p>
            </div>

            <div className="text-left sm:text-right">
              <p className="text-xs text-muted-foreground">Amount</p>
              <p className="text-2xl font-bold text-foreground">
                {formatCurrency(payment.amount, payment.currency)}
              </p>
            </div>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Payment Information</CardTitle>
                <CardDescription>Gateway metadata and settlement state</CardDescription>
              </CardHeader>
              <CardContent className="space-y-2.5 text-sm">
                <div className="flex justify-between gap-2">
                  <span className="text-muted-foreground">Provider</span>
                  <span className="font-medium uppercase">{payment.provider}</span>
                </div>
                <div className="flex justify-between gap-2">
                  <span className="text-muted-foreground">Method</span>
                  <span className="font-medium">{payment.payment_method_type}</span>
                </div>
                <div className="flex justify-between gap-2">
                  <span className="text-muted-foreground">Provider Payment ID</span>
                  <span className="font-mono text-xs">
                    {payment.provider_payment_id || "—"}
                  </span>
                </div>
                <div className="flex justify-between gap-2">
                  <span className="text-muted-foreground">Refunded Amount</span>
                  <span className="font-medium">
                    {formatCurrency(payment.refunded_amount, payment.currency)}
                  </span>
                </div>
                {payment.authorized_at ? (
                  <div className="flex justify-between gap-2">
                    <span className="text-muted-foreground">Authorized At</span>
                    <span>{formatDateTime(payment.authorized_at)}</span>
                  </div>
                ) : null}
                {payment.captured_at ? (
                  <div className="flex justify-between gap-2">
                    <span className="text-muted-foreground">Captured At</span>
                    <span>{formatDateTime(payment.captured_at)}</span>
                  </div>
                ) : null}
                {payment.failure_code || payment.failure_message ? (
                  <div className="rounded-lg border border-destructive/30 bg-red-50/50 p-3 text-xs text-destructive">
                    Failure ({payment.failure_code ?? "error"}):{" "}
                    {payment.failure_message ?? "Payment failed"}
                  </div>
                ) : null}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-base">Related Entities</CardTitle>
                <CardDescription>Associated order and customer references</CardDescription>
              </CardHeader>
              <CardContent className="space-y-3 text-sm">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-muted-foreground">Order ID</span>
                  {canReadOrders ? (
                    <Link
                      to={`/orders/${payment.order_id}`}
                      className="font-mono text-xs text-accent hover:underline"
                    >
                      {payment.order_id}
                    </Link>
                  ) : (
                    <span className="font-mono text-xs">{payment.order_id}</span>
                  )}
                </div>

                <div className="flex items-center justify-between gap-2">
                  <span className="text-muted-foreground">Customer User ID</span>
                  {canManageUsers ? (
                    <Link
                      to={`/customers/${payment.user_id}`}
                      className="font-mono text-xs text-accent hover:underline"
                    >
                      {payment.user_id}
                    </Link>
                  ) : (
                    <span className="font-mono text-xs">{payment.user_id}</span>
                  )}
                </div>
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader>
              <div className="flex items-center gap-2">
                <History className="h-4 w-4 text-accent" aria-hidden="true" />
                <CardTitle className="text-base">Payment Transaction Events</CardTitle>
              </div>
              <CardDescription>
                Immutable financial audit log from GET /api/v1/admin/payments/
                {payment.id}/transactions
              </CardDescription>
            </CardHeader>
            <CardContent>
              {transactions.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  No transaction events recorded yet.
                </p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full border-collapse text-left text-sm">
                    <thead>
                      <tr className="border-b border-border text-xs font-medium text-muted-foreground">
                        <th className="py-2 pr-4">Event Type</th>
                        <th className="py-2 pr-4">Status</th>
                        <th className="py-2 pr-4 text-right">Amount</th>
                        <th className="py-2 pr-4">Reference</th>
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
                            {tx.provider_transaction_id ||
                              tx.provider_response_reference ||
                              "—"}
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
