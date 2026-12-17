import * as React from "react";
import { Link, useParams } from "react-router-dom";
import { isAxiosError } from "axios";
import {
  AlertCircle,
  ArrowLeft,
  ExternalLink,
  Package,
  RefreshCw,
  Truck,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import {
  OrderStatusBadge,
  ShipmentStatusBadge,
} from "@/features/orders/components/order-status-badge";
import { OrderTrackingTimeline } from "@/features/orders/components/order-tracking-timeline";
import { useOrder } from "@/features/orders/hooks/use-order";
import { useOrderShipments } from "@/features/orders/hooks/use-order-tracking";
import { formatDate } from "@/lib/utils";

function isSafeExternalUrl(url: string | null): url is string {
  if (!url) return false;
  return url.startsWith("https://") || url.startsWith("http://");
}

export function OrderTrackingPage(): React.JSX.Element {
  const { orderId } = useParams<{ orderId: string }>();
  const {
    data: order,
    isLoading: orderLoading,
    isError: orderError,
    error: orderErrorObj,
    refetch: refetchOrder,
  } = useOrder(orderId);
  const {
    data: shipments = [],
    isLoading: shipmentsLoading,
    isError: shipmentsError,
    refetch: refetchShipments,
  } = useOrderShipments(order?.id);

  if (orderLoading || shipmentsLoading) {
    return (
      <div className="space-y-6" aria-label="Loading order tracking">
        <Skeleton className="h-8 w-56" />
        <Skeleton className="h-64 w-full rounded-xl" />
      </div>
    );
  }

  const isNotFound =
    isAxiosError(orderErrorObj) &&
    (orderErrorObj.response?.status === 404 ||
      orderErrorObj.response?.status === 403 ||
      orderErrorObj.response?.status === 422);

  if (isNotFound || (!orderError && !order)) {
    return (
      <div className="flex flex-col items-center justify-center rounded-xl border border-border bg-card px-6 py-16 text-center">
        <Package className="h-12 w-12 text-muted-foreground" aria-hidden="true" />
        <h1 className="mt-4 text-2xl font-bold text-foreground">Order not found</h1>
        <p className="mt-2 max-w-md text-sm text-muted-foreground">
          The requested order tracking information could not be found.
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

  if (orderError || shipmentsError || !order) {
    return (
      <div
        role="alert"
        className="flex flex-col items-center justify-center rounded-xl border border-border bg-card px-6 py-16 text-center"
      >
        <AlertCircle className="h-12 w-12 text-destructive" aria-hidden="true" />
        <h1 className="mt-4 text-xl font-bold text-foreground">
          Unable to load tracking details
        </h1>
        <p className="mt-2 max-w-md text-sm text-muted-foreground">
          There was a problem retrieving shipment tracking data. Please try again.
        </p>
        <Button
          type="button"
          variant="outline"
          className="mt-5"
          onClick={() => {
            void refetchOrder();
            void refetchShipments();
          }}
        >
          <RefreshCw className="h-4 w-4" aria-hidden="true" />
          <span>Retry</span>
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 border-b border-border pb-5 sm:flex-row sm:items-end sm:justify-between">
        <div className="space-y-2">
          <Link
            to={`/account/orders/${order.id}`}
            className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
          >
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>Back to Order {order.order_number}</span>
          </Link>
          <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
            Order Tracking
          </h1>
          <div className="flex flex-wrap items-center gap-2">
            <OrderStatusBadge status={order.status} />
            <span className="text-xs text-muted-foreground">
              Placed on {formatDate(order.created_at)}
            </span>
          </div>
        </div>
      </div>

      {shipments.length === 0 ? (
        <Card>
          <CardContent className="flex flex-col items-center justify-center px-6 py-14 text-center">
            <Truck className="h-10 w-10 text-muted-foreground" aria-hidden="true" />
            <h2 className="mt-3 text-lg font-semibold text-foreground">
              No shipments created yet
            </h2>
            <p className="mt-1 max-w-md text-sm text-muted-foreground">
              Your order has not been dispatched yet. Tracking details will appear here once a shipment is created.
            </p>
            <Button variant="outline" asChild className="mt-5">
              <Link to={`/account/orders/${order.id}`}>View order details</Link>
            </Button>
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-6">
          {shipments.map((shipment) => (
            <Card key={shipment.id}>
              <CardHeader className="flex flex-col gap-3 border-b border-border sm:flex-row sm:items-center sm:justify-between">
                <div className="space-y-1">
                  <CardTitle className="flex items-center gap-2 text-lg">
                    <Truck className="h-5 w-5 text-accent" aria-hidden="true" />
                    <span className="font-mono">{shipment.shipment_number}</span>
                  </CardTitle>
                  <p className="text-xs text-muted-foreground">
                    Carrier:{" "}
                    <span className="font-medium uppercase text-foreground">
                      {shipment.carrier_code}
                    </span>
                    {shipment.tracking_number ? (
                      <>
                        {" "}
                        &middot; Tracking:{" "}
                        <span className="font-mono text-foreground">
                          {shipment.tracking_number}
                        </span>
                      </>
                    ) : null}
                    {shipment.estimated_delivery_at ? (
                      <>
                        {" "}
                        &middot; Est. Delivery:{" "}
                        <span className="font-medium text-foreground">
                          {formatDate(shipment.estimated_delivery_at)}
                        </span>
                      </>
                    ) : null}
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <ShipmentStatusBadge status={shipment.status} />
                  {isSafeExternalUrl(shipment.tracking_url) ? (
                    <Button variant="outline" size="sm" asChild>
                      <a
                        href={shipment.tracking_url}
                        target="_blank"
                        rel="noopener noreferrer"
                      >
                        <span>Carrier link</span>
                        <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                      </a>
                    </Button>
                  ) : null}
                </div>
              </CardHeader>

              <CardContent className="pt-6">
                <OrderTrackingTimeline shipment={shipment} />
              </CardContent>
            </Card>
          ))}

          <p className="text-xs text-muted-foreground">
            Tracking events reflect updates recorded by the platform and carrier webhooks; live external carrier polling is not performed automatically.
          </p>
        </div>
      )}
    </div>
  );
}
