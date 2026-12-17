import * as React from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, ArrowRight } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import type { Cart } from "@/features/cart/types/cart.types";
import { formatPrice } from "@/lib/utils";

interface CartSummaryCardProps {
  cart: Cart;
  onProceedToCheckout: () => void;
}

export function CartSummaryCard({
  cart,
  onProceedToCheckout,
}: CartSummaryCardProps): React.JSX.Element {
  const canCheckout = cart.items.length > 0 && !cart.has_unavailable_items;

  return (
    <Card className="h-fit">
      <CardHeader>
        <CardTitle className="text-lg">Order Summary</CardTitle>
      </CardHeader>

      <CardContent className="space-y-4 text-sm">
        <div className="flex items-center justify-between">
          <span className="text-muted-foreground">
            Items ({cart.total_quantity})
          </span>
          <span className="font-medium text-foreground">
            {formatPrice(cart.subtotal, cart.currency)}
          </span>
        </div>

        <div className="flex items-center justify-between">
          <span className="text-muted-foreground">Currency</span>
          <span className="font-mono text-xs font-medium text-foreground">
            {cart.currency}
          </span>
        </div>

        <div className="border-t border-border pt-3">
          <div className="flex items-center justify-between text-base font-bold text-foreground">
            <span>Subtotal</span>
            <span>{formatPrice(cart.subtotal, cart.currency)}</span>
          </div>
          <p className="mt-1.5 text-xs text-muted-foreground">
            Shipping, taxes, and any applicable discounts are calculated at checkout.
          </p>
        </div>

        {cart.has_unavailable_items ? (
          <div
            role="alert"
            className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-warning"
          >
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>
              Some items in your cart are unavailable or exceed current stock. Remove or adjust them before checkout.
            </span>
          </div>
        ) : null}
      </CardContent>

      <CardFooter className="flex flex-col gap-2.5">
        <Button
          type="button"
          size="lg"
          className="w-full"
          disabled={!canCheckout}
          onClick={onProceedToCheckout}
        >
          <span>Proceed to Checkout</span>
          <ArrowRight className="h-4 w-4" aria-hidden="true" />
        </Button>

        <Button variant="outline" size="sm" asChild className="w-full">
          <Link to="/products">Continue Shopping</Link>
        </Button>
      </CardFooter>
    </Card>
  );
}
