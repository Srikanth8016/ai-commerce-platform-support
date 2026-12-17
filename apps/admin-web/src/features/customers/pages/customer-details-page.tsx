import * as React from "react";
import { Link, useParams } from "react-router-dom";
import {
  AlertCircle,
  ArrowLeft,
  ChevronLeft,
  ChevronRight,
  CreditCard,
  Info,
  LifeBuoy,
  RefreshCw,
  RotateCcw,
  ShoppingCart,
  User as UserIcon,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/features/auth/hooks/use-auth";
import {
  useCustomerOrders,
  useCustomerPayments,
  useCustomerReturns,
} from "@/features/customers/hooks/use-customer-context";
import { OrderStatusBadge } from "@/features/orders/components/order-status-badge";
import { formatCurrency, formatDate } from "@/lib/utils";

const PAGE_SIZE = 10;

export function CustomerDetailsPage(): React.JSX.Element {
  const { customerId = "" } = useParams<{ customerId: string }>();
  const { hasPermission } = useAuth();

  const canReadOrders = hasPermission("orders:read");
  const canReadReturns = hasPermission("returns:read");
  const canReadPayments = hasPermission("payments:read");

  const [ordersPage, setOrdersPage] = React.useState(1);
  const [returnsPage, setReturnsPage] = React.useState(1);
  const [paymentsPage, setPaymentsPage] = React.useState(1);

  const ordersQuery = useCustomerOrders(
    customerId,
    canReadOrders,
    PAGE_SIZE,
    (ordersPage - 1) * PAGE_SIZE,
  );
  const returnsQuery = useCustomerReturns(
    customerId,
    canReadReturns,
    PAGE_SIZE,
    (returnsPage - 1) * PAGE_SIZE,
  );
  const paymentsQuery = useCustomerPayments(
    customerId,
    canReadPayments,
    PAGE_SIZE,
    (paymentsPage - 1) * PAGE_SIZE,
  );

  const orderTotalPages = Math.max(
    1,
    Math.ceil((ordersQuery.data?.total ?? 0) / PAGE_SIZE),
  );
  const returnTotalPages = Math.max(
    1,
    Math.ceil((returnsQuery.data?.total ?? 0) / PAGE_SIZE),
  );
  const paymentTotalPages = Math.max(
    1,
    Math.ceil((paymentsQuery.data?.total ?? 0) / PAGE_SIZE),
  );

  return (
    <div className="space-y-6">
      <div>
        <Button asChild variant="ghost" size="sm" className="-ml-2 mb-2">
          <Link to="/customers">
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>Back to Customers</span>
          </Link>
        </Button>

        <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
          Customer Context
        </h1>
        <p className="mt-1 font-mono text-xs text-muted-foreground">
          User ID: {customerId}
        </p>
      </div>

      {/* Profile, Stats & Account Actions (Backend Endpoints Pending) */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <UserIcon className="h-4 w-4 text-accent" aria-hidden="true" />
                <CardTitle className="text-base">Profile, Addresses &amp; Account</CardTitle>
              </div>
              <Badge variant="secondary">Endpoint Pending</Badge>
            </div>
            <CardDescription>
              Customer profile, saved addresses, and account status controls
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="flex items-start gap-2.5 rounded-lg border border-dashed border-border bg-muted/20 p-3.5 text-xs text-muted-foreground">
              <Info className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
              <span>
                The backend does not currently expose admin endpoints for customer profile
                details, saved addresses, or account activation/suspension.
              </span>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <LifeBuoy className="h-4 w-4 text-accent" aria-hidden="true" />
                <CardTitle className="text-base">Support Tickets</CardTitle>
              </div>
              <Badge variant="secondary">Endpoint Pending</Badge>
            </div>
            <CardDescription>Customer support ticket history</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="flex items-start gap-2.5 rounded-lg border border-dashed border-border bg-muted/20 p-3.5 text-xs text-muted-foreground">
              <Info className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
              <span>
                No support ticket module is exposed in the backend{" "}
                <code className="rounded bg-muted px-1 py-0.5">/api/v1</code> router yet.
              </span>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Customer Orders */}
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <ShoppingCart className="h-4 w-4 text-accent" aria-hidden="true" />
              <CardTitle className="text-base">Order History</CardTitle>
            </div>
            {canReadOrders && ordersQuery.data ? (
              <Badge variant="secondary">{ordersQuery.data.total} orders</Badge>
            ) : null}
          </div>
          <CardDescription>
            Orders filtered by user_id via GET /api/v1/admin/orders
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {!canReadOrders ? (
            <p className="text-sm text-muted-foreground">
              Requires <code className="rounded bg-muted px-1 py-0.5 text-xs">orders:read</code>{" "}
              permission.
            </p>
          ) : ordersQuery.isLoading ? (
            <Skeleton className="h-24 w-full" />
          ) : ordersQuery.isError ? (
            <div className="flex items-center justify-between rounded-lg border border-destructive/30 bg-red-50/60 p-3 text-sm text-destructive">
              <span className="flex items-center gap-2">
                <AlertCircle className="h-4 w-4" aria-hidden="true" />
                Failed to load customer orders.
              </span>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => void ordersQuery.refetch()}
              >
                <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Retry</span>
              </Button>
            </div>
          ) : (ordersQuery.data?.items.length ?? 0) === 0 ? (
            <p className="text-sm text-muted-foreground">
              No orders found for this customer.
            </p>
          ) : (
            <>
              <div className="overflow-x-auto">
                <table className="w-full border-collapse text-left text-sm">
                  <thead>
                    <tr className="border-b border-border text-xs font-medium text-muted-foreground">
                      <th className="py-2 pr-4">Order</th>
                      <th className="py-2 pr-4">Date</th>
                      <th className="py-2 pr-4">Status</th>
                      <th className="py-2 pr-4">Payment</th>
                      <th className="py-2 text-right">Total</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {ordersQuery.data?.items.map((order) => (
                      <tr key={order.id} className="hover:bg-muted/30">
                        <td className="py-2.5 pr-4 font-medium">
                          <Link
                            to={`/orders/${order.id}`}
                            className="text-foreground hover:text-accent hover:underline"
                          >
                            {order.order_number}
                          </Link>
                        </td>
                        <td className="py-2.5 pr-4 text-muted-foreground">
                          {formatDate(order.created_at)}
                        </td>
                        <td className="py-2.5 pr-4">
                          <OrderStatusBadge status={order.status} />
                        </td>
                        <td className="py-2.5 pr-4">
                          <OrderStatusBadge status={order.payment_status} />
                        </td>
                        <td className="py-2.5 text-right font-medium">
                          {formatCurrency(order.total_amount, order.currency)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {orderTotalPages > 1 ? (
                <div className="flex items-center justify-between border-t border-border pt-3 text-xs text-muted-foreground">
                  <span>
                    Page {ordersPage} of {orderTotalPages}
                  </span>
                  <div className="flex gap-2">
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      disabled={ordersPage <= 1}
                      onClick={() => setOrdersPage((p) => p - 1)}
                    >
                      <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>Prev</span>
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      disabled={ordersPage >= orderTotalPages}
                      onClick={() => setOrdersPage((p) => p + 1)}
                    >
                      <span>Next</span>
                      <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
                    </Button>
                  </div>
                </div>
              ) : null}
            </>
          )}
        </CardContent>
      </Card>

      {/* Customer Returns & Payments Context */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <RotateCcw className="h-4 w-4 text-accent" aria-hidden="true" />
                <CardTitle className="text-base">Return Requests</CardTitle>
              </div>
              {canReadReturns && returnsQuery.data ? (
                <Badge variant="secondary">{returnsQuery.data.total} total</Badge>
              ) : null}
            </div>
            <CardDescription>GET /api/v1/admin/returns?user_id=...</CardDescription>
          </CardHeader>
          <CardContent>
            {!canReadReturns ? (
              <p className="text-sm text-muted-foreground">
                Requires <code className="rounded bg-muted px-1 py-0.5 text-xs">returns:read</code>{" "}
                permission.
              </p>
            ) : returnsQuery.isLoading ? (
              <Skeleton className="h-20 w-full" />
            ) : returnsQuery.isError ? (
              <p className="text-sm text-destructive">Failed to load returns.</p>
            ) : (returnsQuery.data?.items.length ?? 0) === 0 ? (
              <p className="text-sm text-muted-foreground">No return requests found.</p>
            ) : (
              <div className="space-y-3">
                <ul className="space-y-2 text-sm">
                  {returnsQuery.data?.items.map((ret) => (
                    <li
                      key={ret.id}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border p-3"
                    >
                      <div>
                        <p className="font-medium text-foreground">{ret.return_number}</p>
                        <p className="text-xs text-muted-foreground">
                          Reason: {ret.return_reason.replace(/_/g, " ")} ·{" "}
                          {formatDate(ret.requested_at)}
                        </p>
                      </div>
                      <div className="flex items-center gap-2">
                        <OrderStatusBadge status={ret.status} />
                        <Link
                          to={`/orders/${ret.order_id}`}
                          className="text-xs font-medium text-accent hover:underline"
                        >
                          Order
                        </Link>
                      </div>
                    </li>
                  ))}
                </ul>
                {returnTotalPages > 1 ? (
                  <div className="flex justify-end gap-2">
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      disabled={returnsPage <= 1}
                      onClick={() => setReturnsPage((p) => p - 1)}
                    >
                      Prev
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      disabled={returnsPage >= returnTotalPages}
                      onClick={() => setReturnsPage((p) => p + 1)}
                    >
                      Next
                    </Button>
                  </div>
                ) : null}
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <CreditCard className="h-4 w-4 text-accent" aria-hidden="true" />
                <CardTitle className="text-base">Payment Records</CardTitle>
              </div>
              {canReadPayments && paymentsQuery.data ? (
                <Badge variant="secondary">{paymentsQuery.data.total} total</Badge>
              ) : null}
            </div>
            <CardDescription>GET /api/v1/admin/payments?user_id=...</CardDescription>
          </CardHeader>
          <CardContent>
            {!canReadPayments ? (
              <p className="text-sm text-muted-foreground">
                Requires <code className="rounded bg-muted px-1 py-0.5 text-xs">payments:read</code>{" "}
                permission.
              </p>
            ) : paymentsQuery.isLoading ? (
              <Skeleton className="h-20 w-full" />
            ) : paymentsQuery.isError ? (
              <p className="text-sm text-destructive">Failed to load payments.</p>
            ) : (paymentsQuery.data?.items.length ?? 0) === 0 ? (
              <p className="text-sm text-muted-foreground">No payment records found.</p>
            ) : (
              <div className="space-y-3">
                <ul className="space-y-2 text-sm">
                  {paymentsQuery.data?.items.map((payment) => (
                    <li
                      key={payment.id}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border p-3"
                    >
                      <div>
                        <p className="font-medium text-foreground">
                          {formatCurrency(payment.amount, payment.currency)}
                        </p>
                        <p className="text-xs text-muted-foreground">
                          {payment.provider} · {payment.payment_method_type} ·{" "}
                          {formatDate(payment.created_at)}
                        </p>
                      </div>
                      <div className="flex items-center gap-2">
                        <OrderStatusBadge status={payment.status} />
                        <Link
                          to={`/orders/${payment.order_id}`}
                          className="text-xs font-medium text-accent hover:underline"
                        >
                          Order
                        </Link>
                      </div>
                    </li>
                  ))}
                </ul>
                {paymentTotalPages > 1 ? (
                  <div className="flex justify-end gap-2">
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      disabled={paymentsPage <= 1}
                      onClick={() => setPaymentsPage((p) => p - 1)}
                    >
                      Prev
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      disabled={paymentsPage >= paymentTotalPages}
                      onClick={() => setPaymentsPage((p) => p + 1)}
                    >
                      Next
                    </Button>
                  </div>
                ) : null}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
