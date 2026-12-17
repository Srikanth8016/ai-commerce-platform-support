import * as React from "react";
import { Link } from "react-router-dom";
import {
  CheckCircle2,
  Clock,
  CreditCard,
  Loader2,
  MapPin,
  Package,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useCompleteOrderPayment } from "@/features/checkout/hooks/use-place-order";
import type { PaymentResponse } from "@/features/checkout/types/payment.types";
import type { Order } from "@/features/orders/types/order.types";
import { formatDate, formatPrice, parseDecimal } from "@/lib/utils";

interface OrderConfirmationProps {
  order: Order;
  payments: PaymentResponse[];
}

export function OrderConfirmation({
  order,
  payments,
}: OrderConfirmationProps): React.JSX.Element {
  const completePayment = useCompleteOrderPayment();
  const isPaid = order.payment_status === "paid";
  const isCancelled = order.status === "cancelled";
  const canRetryPayment = !isPaid && !isCancelled;

  const discount = parseDecimal(order.discount_amount);
  const addr = order.shipping_address_snapshot;

  return (
    <div className="space-y-8">
      <section
        aria-label="Order confirmation status"
        className="rounded-2xl border border-border bg-card p-6 sm:p-8"
      >
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div className="space-y-2">
            <div className="flex items-center gap-2">
              {isPaid ? (
                <CheckCircle2 className="h-6 w-6 text-success" aria-hidden="true" />
              ) : (
                <Clock className="h-6 w-6 text-warning" aria-hidden="true" />
              )}
              <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
                {isPaid ? "Order Confirmed & Paid" : "Order Placed — Payment Pending"}
              </h1>
            </div>

            <p className="text-sm text-muted-foreground">
              Order <span className="font-mono font-semibold text-foreground">{order.order_number}</span>{" "}
              placed on {formatDate(order.created_at)}.
            </p>
          </div>

          <div className="flex flex-wrap gap-2">
            <Badge variant={isCancelled ? "destructive" : "secondary"}>
              Order: {order.status}
            </Badge>
            <Badge variant={isPaid ? "success" : "warning"}>
              Payment: {order.payment_status}
            </Badge>
            <Badge variant="secondary">
              Fulfillment: {order.fulfillment_status}
            </Badge>
          </div>
        </div>

        {canRetryPayment ? (
          <div
            role="status"
            className="mt-6 flex flex-col items-start justify-between gap-4 rounded-xl border border-amber-200 bg-amber-50 p-4 sm:flex-row sm:items-center"
          >
            <div className="space-y-1">
              <p className="text-sm font-semibold text-foreground">
                Payment is currently {order.payment_status}
              </p>
              <p className="text-xs text-muted-foreground">
                Complete your sandbox payment intent to mark this order as paid.
              </p>
            </div>
            <Button
              type="button"
              size="sm"
              disabled={completePayment.isPending}
              onClick={() => completePayment.mutate(order.id)}
            >
              {completePayment.isPending ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                  <span>Processing payment...</span>
                </>
              ) : (
                <>
                  <CreditCard className="h-4 w-4" aria-hidden="true" />
                  <span>Complete Payment</span>
                </>
              )}
            </Button>
          </div>
        ) : null}
      </section>

      <div className="grid gap-8 lg:grid-cols-[1fr_360px]">
        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="text-lg">Ordered Items</CardTitle>
            </CardHeader>
            <CardContent>
              <ul className="divide-y divide-border">
                {order.items.map((item) => (
                  <li
                    key={item.id}
                    className="flex items-start justify-between gap-4 py-4 first:pt-0 last:pb-0"
                  >
                    <div className="flex items-start gap-3">
                      <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-lg border border-border bg-muted text-muted-foreground">
                        <Package className="h-6 w-6 opacity-70" aria-hidden="true" />
                      </div>
                      <div className="space-y-1">
                        <p className="text-sm font-semibold text-foreground">
                          {item.product_name_snapshot}
                        </p>
                        {item.variant_name_snapshot ? (
                          <p className="text-xs text-muted-foreground">
                            Option: {item.variant_name_snapshot}
                          </p>
                        ) : null}
                        <p className="text-xs text-muted-foreground">
                          SKU: {item.sku_snapshot} &middot; Qty: {item.quantity} &times;{" "}
                          {formatPrice(item.unit_price, item.currency)}
                        </p>
                      </div>
                    </div>

                    <span className="text-sm font-bold text-foreground">
                      {formatPrice(item.line_subtotal, item.currency)}
                    </span>
                  </li>
                ))}
              </ul>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-lg">
                <MapPin className="h-5 w-5 text-accent" aria-hidden="true" />
                <span>Delivery Address</span>
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-1 text-sm text-muted-foreground">
              <p className="font-semibold text-foreground">{addr.full_name}</p>
              <p>{addr.line1}</p>
              {addr.line2 ? <p>{addr.line2}</p> : null}
              <p>
                {addr.city}, {addr.state} {addr.postal_code}
              </p>
              <p>{addr.country}</p>
              <p className="pt-1">Phone: {addr.phone_number}</p>
              {order.shipping_method ? (
                <p className="pt-1 capitalize">
                  Shipping method: <span className="text-foreground">{order.shipping_method}</span>
                </p>
              ) : null}
            </CardContent>
          </Card>
        </div>

        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="text-lg">Order Totals</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3 text-sm">
              <div className="flex items-center justify-between">
                <span className="text-muted-foreground">Subtotal</span>
                <span className="font-medium text-foreground">
                  {formatPrice(order.subtotal, order.currency)}
                </span>
              </div>
              {discount > 0 ? (
                <div className="flex items-center justify-between text-success">
                  <span>Discount</span>
                  <span>-{formatPrice(order.discount_amount, order.currency)}</span>
                </div>
              ) : null}
              <div className="flex items-center justify-between">
                <span className="text-muted-foreground">Shipping</span>
                <span className="font-medium text-foreground">
                  {formatPrice(order.shipping_amount, order.currency)}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-muted-foreground">Tax</span>
                <span className="font-medium text-foreground">
                  {formatPrice(order.tax_amount, order.currency)}
                </span>
              </div>
              <div className="flex items-center justify-between border-t border-border pt-3 text-base font-bold text-foreground">
                <span>Total ({order.currency})</span>
                <span>{formatPrice(order.total_amount, order.currency)}</span>
              </div>
            </CardContent>
          </Card>

          {payments.length > 0 ? (
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Payment Attempts</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2 text-xs">
                {payments.map((payment) => (
                  <div
                    key={payment.id}
                    className="flex items-center justify-between rounded-lg border border-border p-2.5"
                  >
                    <div>
                      <p className="font-medium capitalize text-foreground">
                        {payment.provider} ({payment.payment_method_type})
                      </p>
                      <p className="text-muted-foreground">
                        {formatPrice(payment.amount, payment.currency)}
                      </p>
                    </div>
                    <Badge variant={payment.status === "captured" ? "success" : "secondary"}>
                      {payment.status}
                    </Badge>
                  </div>
                ))}
              </CardContent>
            </Card>
          ) : null}

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Next Steps</CardTitle>
            </CardHeader>
            <CardContent className="flex flex-col gap-2.5">
              <Button asChild>
                <Link to={`/account/orders/${order.id}`}>View Order Details</Link>
              </Button>
              <Button variant="outline" asChild>
                <Link to="/products">Continue Shopping</Link>
              </Button>
              <Button variant="ghost" asChild>
                <Link to="/account/orders">Order History</Link>
              </Button>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
