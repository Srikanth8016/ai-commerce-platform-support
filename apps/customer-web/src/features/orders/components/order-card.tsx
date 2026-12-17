import * as React from "react";
import { Link } from "react-router-dom";
import { ArrowRight, Truck } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import {
  FulfillmentStatusBadge,
  OrderStatusBadge,
  PaymentStatusBadge,
} from "@/features/orders/components/order-status-badge";
import type { Order } from "@/features/orders/types/order.types";
import { formatDate, formatPrice } from "@/lib/utils";

interface OrderCardProps {
  order: Order;
}

export function OrderCard({ order }: OrderCardProps): React.JSX.Element {
  const itemCount = order.items.reduce((sum, item) => sum + item.quantity, 0);
  const canTrack = order.status !== "cancelled";

  return (
    <Card>
      <CardContent className="flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-2">
          <div className="flex flex-wrap items-center gap-2">
            <Link
              to={`/account/orders/${order.id}`}
              className="font-mono text-base font-bold text-foreground hover:text-accent"
            >
              {order.order_number}
            </Link>
            <span className="text-xs text-muted-foreground">
              &middot; {formatDate(order.created_at)}
            </span>
          </div>

          <div className="flex flex-wrap gap-2">
            <OrderStatusBadge status={order.status} />
            <PaymentStatusBadge status={order.payment_status} />
            <FulfillmentStatusBadge status={order.fulfillment_status} />
          </div>

          <p className="text-xs text-muted-foreground">
            {itemCount} {itemCount === 1 ? "item" : "items"} &middot; Total{" "}
            <span className="font-semibold text-foreground">
              {formatPrice(order.total_amount, order.currency)}
            </span>{" "}
            ({order.currency})
          </p>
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

          <Button size="sm" asChild>
            <Link to={`/account/orders/${order.id}`}>
              <span>View details</span>
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
