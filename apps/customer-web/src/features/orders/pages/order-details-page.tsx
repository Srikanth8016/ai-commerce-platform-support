import * as React from "react";
import { Link, useParams } from "react-router-dom";
import { isAxiosError } from "axios";
import {
  AlertCircle,
  ArrowLeft,
  CreditCard,
  Loader2,
  MapPin,
  Package,
  RefreshCw,
  RotateCcw,
  Truck,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { CancelOrderDialog } from "@/features/orders/components/cancel-order-dialog";
import { OrderItems } from "@/features/orders/components/order-items";
import {
  FulfillmentStatusBadge,
  OrderStatusBadge,
  PaymentStatusBadge,
  ShipmentStatusBadge,
} from "@/features/orders/components/order-status-badge";
import { OrderSummary } from "@/features/orders/components/order-summary";
import { useCancelOrder } from "@/features/orders/hooks/use-cancel-order";
import {
  useMyRefunds,
  useOrder,
  useOrderPayments,
} from "@/features/orders/hooks/use-order";
import { useOrderShipments } from "@/features/orders/hooks/use-order-tracking";
import { useReorder } from "@/features/orders/hooks/use-reorder";
import { formatDate, formatPrice } from "@/lib/utils";

export function OrderDetailsPage(): React.JSX.Element {
  const { orderId } = useParams<{ orderId: string }>();
  const { data: order, isLoading, isError, error, refetch } = useOrder(orderId);
  const { data: payments = [] } = useOrderPayments(order?.id);
  const { data: shipments = [] } = useOrderShipments(order?.id);
  const { data: refundsPage } = useMyRefunds(Boolean(order));

  const cancelOrder = useCancelOrder();
  const reorder = useReorder();

  if (isLoading) {
    return (
      <div className="space-y-6" aria-label="Loading order details">
        <Skeleton className="h-8 w-56" />
        <div className="grid gap-8 lg:grid-cols-[1fr_360px]">
          <div className="space-y-6">
            <Skeleton className="h-56 w-full rounded-xl" />
            <Skeleton className="h-44 w-full rounded-xl" />
          </div>
          <Skeleton className="h-72 w-full rounded-xl" />
        </div>
      </div>
    );
  }

  const isNotFoundOrForbidden =
    isAxiosError(error) &&
    (error.response?.status === 404 ||
      error.response?.status === 403 ||
      error.response?.status === 422);

  if (isNotFoundOrForbidden || (!isError && !order)) {
    return (
      <div className="flex flex-col items-center justify-center rounded-xl border border-border bg-card px-6 py-16 text-center">
        <Package className="h-12 w-12 text-muted-foreground" aria-hidden="true" />
        <h1 className="mt-4 text-2xl font-bold text-foreground">Order not found</h1>
        <p className="mt-2 max-w-md text-sm text-muted-foreground">
          The requested order could not be found.
        </p>
        <Button asChild className="mt-6">
          <Link to="/account/orders">
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>Back to Order History</span>
          </Link>
        </Button>
      </div>
    );
  }

  if (isError || !order) {
    return (
      <div
        role="alert"
        className="flex flex-col items-center justify-center rounded-xl border border-border bg-card px-6 py-16 text-center"
      >
        <AlertCircle className="h-12 w-12 text-destructive" aria-hidden="true" />
        <h1 className="mt-4 text-xl font-bold text-foreground">Unable to load order</h1>
        <p className="mt-2 max-w-md text-sm text-muted-foreground">
          There was a problem retrieving this order. Please try again.
        </p>
        <Button type="button" variant="outline" className="mt-5" onClick={() => void refetch()}>
          <RefreshCw className="h-4 w-4" aria-hidden="true" />
          <span>Retry</span>
        </Button>
      </div>
    );
  }

  // Matches backend CUSTOMER_CANCELLABLE_STATUSES: pending | confirmed
  const isCancellable = order.status === "pending" || order.status === "confirmed";
  const canTrack = order.status !== "cancelled";
  const orderRefunds = (refundsPage?.items ?? []).filter((r) => r.order_id === order.id);
  const addr = order.shipping_address_snapshot;
  const primaryShipment = shipments[0] ?? null;

  return (
    <div className="space-y-8">
      <div className="flex flex-col gap-4 border-b border-border pb-6 sm:flex-row sm:items-start sm:justify-between">
        <div className="space-y-2">
          <Link
            to="/account/orders"
            className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
          >
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>Order History</span>
          </Link>
          <h1 className="font-mono text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
            {order.order_number}
          </h1>
          <p className="text-sm text-muted-foreground">
            Placed on {formatDate(order.created_at)} &middot; Currency: {order.currency}
          </p>
          <div className="flex flex-wrap gap-2 pt-1">
            <OrderStatusBadge status={order.status} />
            <PaymentStatusBadge status={order.payment_status} />
            <FulfillmentStatusBadge status={order.fulfillment_status} />
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {canTrack ? (
            <Button variant="outline" size="sm" asChild>
              <Link to={`/account/orders/${order.id}/tracking`}>
                <Truck className="h-4 w-4" aria-hidden="true" />
                <span>Track order</span>
              </Link>
            </Button>
          ) : null}

          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={reorder.isPending}
            onClick={() => reorder.mutate(order.items)}
          >
            {reorder.isPending ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                <span>Adding to cart...</span>
              </>
            ) : (
              <>
                <RotateCcw className="h-4 w-4" aria-hidden="true" />
                <span>Reorder</span>
              </>
            )}
          </Button>

          {order.status === "delivered" ? (
            <Button variant="outline" size="sm" asChild>
              <Link to={`/account/orders/${order.id}/return`}>Request return</Link>
            </Button>
          ) : null}

          <Button variant="outline" size="sm" asChild>
            <Link to={`/assistant?orderId=${encodeURIComponent(order.id)}`}>
              Get order support
            </Link>
          </Button>

          {isCancellable ? (
            <CancelOrderDialog
              orderNumber={order.order_number}
              isPending={cancelOrder.isPending}
              onConfirm={(reason) =>
                cancelOrder.mutate({
                  orderId: order.id,
                  payload: reason ? { reason } : {},
                })
              }
            />
          ) : null}
        </div>
      </div>

      <div className="grid gap-8 lg:grid-cols-[1fr_360px]">
        <div className="space-y-6">
          <OrderItems items={order.items} orderStatus={order.status} />

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-lg">
                <MapPin className="h-5 w-5 text-accent" aria-hidden="true" />
                <span>Delivery Information</span>
              </CardTitle>
            </CardHeader>
            <CardContent className="grid gap-6 sm:grid-cols-2">
              <div className="space-y-1 text-sm text-muted-foreground">
                <p className="font-semibold text-foreground">{addr.full_name}</p>
                <p>{addr.line1}</p>
                {addr.line2 ? <p>{addr.line2}</p> : null}
                <p>
                  {addr.city}, {addr.state} {addr.postal_code}
                </p>
                <p>{addr.country}</p>
                <p className="pt-1">Phone: {addr.phone_number}</p>
              </div>

              <div className="space-y-2 text-sm">
                {order.shipping_method ? (
                  <div>
                    <span className="text-muted-foreground">Shipping method: </span>
                    <span className="font-medium capitalize text-foreground">
                      {order.shipping_method}
                    </span>
                  </div>
                ) : null}
                {primaryShipment ? (
                  <>
                    <div className="flex items-center gap-2">
                      <span className="text-muted-foreground">Shipment status:</span>
                      <ShipmentStatusBadge status={primaryShipment.status} />
                    </div>
                    <div>
                      <span className="text-muted-foreground">Carrier: </span>
                      <span className="font-medium uppercase text-foreground">
                        {primaryShipment.carrier_code}
                      </span>
                    </div>
                    {primaryShipment.tracking_number ? (
                      <div>
                        <span className="text-muted-foreground">Tracking number: </span>
                        <span className="font-mono text-foreground">
                          {primaryShipment.tracking_number}
                        </span>
                      </div>
                    ) : null}
                    {primaryShipment.estimated_delivery_at ? (
                      <div>
                        <span className="text-muted-foreground">Estimated delivery: </span>
                        <span className="font-medium text-foreground">
                          {formatDate(primaryShipment.estimated_delivery_at)}
                        </span>
                      </div>
                    ) : null}
                  </>
                ) : (
                  <p className="text-xs text-muted-foreground">
                    Shipment details will appear once fulfillment begins.
                  </p>
                )}
              </div>
            </CardContent>
          </Card>
        </div>

        <div className="space-y-6">
          <OrderSummary order={order} refunds={orderRefunds} />

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-lg">
                <CreditCard className="h-5 w-5 text-accent" aria-hidden="true" />
                <span>Payment Information</span>
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3 text-sm">
              <div className="flex items-center justify-between">
                <span className="text-muted-foreground">Status</span>
                <PaymentStatusBadge status={order.payment_status} />
              </div>

              {payments.length > 0 ? (
                <div className="space-y-2 border-t border-border pt-3">
                  {payments.map((payment) => (
                    <div
                      key={payment.id}
                      className="space-y-1 rounded-lg border border-border p-2.5 text-xs"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-medium capitalize text-foreground">
                          {payment.payment_method_type} ({payment.provider})
                        </span>
                        <Badge variant={payment.status === "captured" ? "success" : "secondary"}>
                          {payment.status}
                        </Badge>
                      </div>
                      <p className="text-muted-foreground">
                        Amount: {formatPrice(payment.amount, payment.currency)}
                      </p>
                      {payment.provider_payment_id ? (
                        <p className="font-mono text-muted-foreground">
                          Ref: {payment.provider_payment_id}
                        </p>
                      ) : null}
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-muted-foreground">
                  No payment attempts recorded yet.
                </p>
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
