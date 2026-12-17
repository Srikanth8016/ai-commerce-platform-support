import * as React from "react";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { Order, Refund } from "@/features/orders/types/order.types";
import { formatPrice, parseDecimal } from "@/lib/utils";

interface OrderSummaryProps {
  order: Order;
  refunds?: Refund[];
}

export function OrderSummary({
  order,
  refunds = [],
}: OrderSummaryProps): React.JSX.Element {
  const discount = parseDecimal(order.discount_amount);
  const totalRefunded = refunds.reduce(
    (sum, refund) =>
      refund.status === "succeeded" ? sum + parseDecimal(refund.amount) : sum,
    0,
  );

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-lg">Price Breakdown</CardTitle>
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
            <span>Discounts</span>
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
          <span>Order Total ({order.currency})</span>
          <span>{formatPrice(order.total_amount, order.currency)}</span>
        </div>

        {totalRefunded > 0 ? (
          <div className="flex items-center justify-between border-t border-border pt-3 text-sm text-success">
            <span>Refunded Amount</span>
            <span className="font-semibold">
              {formatPrice(totalRefunded, order.currency)}
            </span>
          </div>
        ) : null}

        {refunds.length > 0 ? (
          <div className="space-y-1.5 border-t border-border pt-3">
            <p className="text-xs font-medium text-muted-foreground">Refund Status</p>
            {refunds.map((refund) => (
              <div key={refund.id} className="flex items-center justify-between text-xs">
                <span className="font-mono text-foreground">{refund.refund_number}</span>
                <Badge variant="secondary" className="capitalize">
                  {refund.status}
                </Badge>
              </div>
            ))}
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}
