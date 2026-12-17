import * as React from "react";
import { Link } from "react-router-dom";
import { ArrowLeft, ShieldCheck } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export function CheckoutPlaceholderPage(): React.JSX.Element {
  return (
    <div className="mx-auto max-w-2xl py-6">
      <Card>
        <CardHeader className="space-y-2">
          <Badge variant="secondary" className="w-fit">
            Upcoming Phase
          </Badge>
          <CardTitle className="flex items-center gap-2 text-2xl">
            <ShieldCheck className="h-6 w-6 text-accent" aria-hidden="true" />
            <span>Checkout</span>
          </CardTitle>
          <CardDescription>
            Order placement, shipping address selection, and payment processing will be implemented in the next storefront phase.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-wrap gap-3">
          <Button asChild>
            <Link to="/cart">
              <ArrowLeft className="h-4 w-4" aria-hidden="true" />
              <span>Return to Cart</span>
            </Link>
          </Button>
          <Button variant="outline" asChild>
            <Link to="/products">Continue Shopping</Link>
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}
