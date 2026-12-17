import * as React from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, Loader2, Lock, Package } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import type { Cart } from "@/features/cart/types/cart.types";
import { formatPrice } from "@/lib/utils";

interface CheckoutOrderSummaryProps {
  cart: Cart;
  shippingMethod: string;
  isSubmitting: boolean;
}

export function CheckoutOrderSummary({
  cart,
  shippingMethod,
  isSubmitting,
}: CheckoutOrderSummaryProps): React.JSX.Element {
  const canPlaceOrder = cart.items.length > 0 && !cart.has_unavailable_items && !isSubmitting;

  return (
    <Card className="h-fit">
      <CardHeader>
        <CardTitle className="text-lg">Order Review</CardTitle>
      </CardHeader>

      <CardContent className="space-y-4">
        <ul className="divide-y divide-border" aria-label="Checkout items">
          {cart.items.map((item) => (
            <li key={item.id} className="flex items-start justify-between gap-3 py-3 first:pt-0">
              <div className="flex items-start gap-3">
                <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-md border border-border bg-muted text-muted-foreground">
                  <Package className="h-5 w-5 opacity-70" aria-hidden="true" />
                </div>
                <div className="space-y-0.5">
                  <p className="text-sm font-medium text-foreground">{item.product_name}</p>
                  {item.variant_name ? (
                    <p className="text-xs text-muted-foreground">{item.variant_name}</p>
                  ) : null}
                  <p className="text-xs text-muted-foreground">
                    Qty: {item.quantity} &times; {formatPrice(item.current_unit_price, item.currency)}
                  </p>
                </div>
              </div>

              <span className="text-sm font-semibold text-foreground">
                {formatPrice(item.line_subtotal, item.currency)}
              </span>
            </li>
          ))}
        </ul>

        <div className="space-y-2 border-t border-border pt-4 text-sm">
          <div className="flex items-center justify-between">
            <span className="text-muted-foreground">Items ({cart.total_quantity})</span>
            <span className="font-medium text-foreground">
              {formatPrice(cart.subtotal, cart.currency)}
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-muted-foreground">Shipping method</span>
            <span className="capitalize text-foreground">{shippingMethod}</span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-muted-foreground">Currency</span>
            <span className="font-mono text-xs text-foreground">{cart.currency}</span>
          </div>
        </div>

        <div className="border-t border-border pt-3">
          <div className="flex items-center justify-between text-base font-bold text-foreground">
            <span>Cart Subtotal</span>
            <span>{formatPrice(cart.subtotal, cart.currency)}</span>
          </div>
          <p className="mt-1.5 text-xs text-muted-foreground">
            Final tax, shipping charges, and order total are authoritatively calculated by the backend upon order placement.
          </p>
        </div>

        {cart.has_unavailable_items ? (
          <div
            role="alert"
            className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-warning"
          >
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>
              Some items in your cart are no longer available. Return to your cart to update them.
            </span>
          </div>
        ) : null}
      </CardContent>

      <CardFooter className="flex flex-col gap-2.5">
        <Button
          type="submit"
          size="lg"
          className="w-full"
          disabled={!canPlaceOrder}
        >
          {isSubmitting ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              <span>Placing order...</span>
            </>
          ) : (
            <>
              <Lock className="h-4 w-4" aria-hidden="true" />
              <span>Place Order</span>
            </>
          )}
        </Button>

        <Button variant="outline" size="sm" asChild className="w-full">
          <Link to="/cart">Back to Cart</Link>
        </Button>
      </CardFooter>
    </Card>
  );
}
