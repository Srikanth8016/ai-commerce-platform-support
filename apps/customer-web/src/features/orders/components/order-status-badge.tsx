import * as React from "react";

import { Badge, type BadgeProps } from "@/components/ui/badge";
import type {
  FulfillmentStatus,
  OrderPaymentStatus,
  OrderStatus,
  ShipmentStatus,
} from "@/features/orders/types/order.types";

type StatusVariant = NonNullable<BadgeProps["variant"]>;

const ORDER_STATUS_VARIANT: Record<OrderStatus, StatusVariant> = {
  pending: "warning",
  confirmed: "secondary",
  processing: "secondary",
  shipped: "default",
  delivered: "success",
  cancelled: "destructive",
};

const PAYMENT_STATUS_VARIANT: Record<OrderPaymentStatus, StatusVariant> = {
  pending: "warning",
  authorized: "secondary",
  paid: "success",
  failed: "destructive",
  refunded: "secondary",
  partially_refunded: "secondary",
};

const FULFILLMENT_STATUS_VARIANT: Record<FulfillmentStatus, StatusVariant> = {
  unfulfilled: "secondary",
  partially_fulfilled: "warning",
  fulfilled: "success",
  cancelled: "destructive",
};

const SHIPMENT_STATUS_VARIANT: Record<ShipmentStatus, StatusVariant> = {
  pending: "secondary",
  ready_to_ship: "secondary",
  packed: "secondary",
  dispatched: "default",
  in_transit: "default",
  out_for_delivery: "default",
  delivered: "success",
  delivery_failed: "destructive",
  returned_to_sender: "destructive",
  cancelled: "destructive",
};

function formatStatusLabel(value: string): string {
  return value.replace(/_/g, " ");
}

export function OrderStatusBadge({ status }: { status: OrderStatus }): React.JSX.Element {
  return (
    <Badge variant={ORDER_STATUS_VARIANT[status]} className="capitalize">
      Order: {formatStatusLabel(status)}
    </Badge>
  );
}

export function PaymentStatusBadge({
  status,
}: {
  status: OrderPaymentStatus;
}): React.JSX.Element {
  return (
    <Badge variant={PAYMENT_STATUS_VARIANT[status]} className="capitalize">
      Payment: {formatStatusLabel(status)}
    </Badge>
  );
}

export function FulfillmentStatusBadge({
  status,
}: {
  status: FulfillmentStatus;
}): React.JSX.Element {
  return (
    <Badge variant={FULFILLMENT_STATUS_VARIANT[status]} className="capitalize">
      Fulfillment: {formatStatusLabel(status)}
    </Badge>
  );
}

export function ShipmentStatusBadge({
  status,
}: {
  status: ShipmentStatus;
}): React.JSX.Element {
  return (
    <Badge variant={SHIPMENT_STATUS_VARIANT[status]} className="capitalize">
      {formatStatusLabel(status)}
    </Badge>
  );
}
