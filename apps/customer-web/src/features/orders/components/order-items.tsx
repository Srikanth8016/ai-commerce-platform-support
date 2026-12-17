import * as React from "react";
import { Link } from "react-router-dom";
import { Package, Star } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { OrderItem, OrderStatus } from "@/features/orders/types/order.types";
import { formatPrice } from "@/lib/utils";

interface OrderItemsProps {
  items: OrderItem[];
  orderStatus: OrderStatus;
}

export function OrderItems({
  items,
  orderStatus,
}: OrderItemsProps): React.JSX.Element {
  const canReviewProducts = orderStatus === "delivered";

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-lg">Ordered Items</CardTitle>
      </CardHeader>
      <CardContent>
        <ul className="divide-y divide-border">
          {items.map((item) => (
            <li
              key={item.id}
              className="flex flex-col justify-between gap-4 py-4 first:pt-0 last:pb-0 sm:flex-row sm:items-center"
            >
              <div className="flex items-start gap-3">
                <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-lg border border-border bg-muted text-muted-foreground">
                  <Package className="h-6 w-6 opacity-70" aria-hidden="true" />
                </div>

                <div className="space-y-1">
                  {item.product_id ? (
                    <Link
                      to={`/products/${item.product_id}`}
                      className="text-sm font-semibold text-foreground hover:text-accent"
                    >
                      {item.product_name_snapshot}
                    </Link>
                  ) : (
                    <p className="text-sm font-semibold text-foreground">
                      {item.product_name_snapshot}
                    </p>
                  )}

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

              <div className="flex items-center justify-between gap-3 sm:flex-col sm:items-end">
                <span className="text-sm font-bold text-foreground">
                  {formatPrice(item.line_subtotal, item.currency)}
                </span>

                {canReviewProducts && item.product_id ? (
                  <Button variant="outline" size="sm" asChild>
                    <Link to={`/products/${item.product_id}`}>
                      <Star className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>Write a review</span>
                    </Link>
                  </Button>
                ) : null}
              </div>
            </li>
          ))}
        </ul>
      </CardContent>
    </Card>
  );
}
