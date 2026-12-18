import * as React from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, MapPin, ShoppingBag } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export function AddressBookPage(): React.JSX.Element {
  return (
    <div className="space-y-6">
      <div className="border-b border-border pb-5">
        <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
          Address Book
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Manage your saved delivery and billing addresses.
        </p>
      </div>

      <div
        role="status"
        className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-foreground"
      >
        <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-warning" aria-hidden="true" />
        <div className="space-y-1">
          <p className="font-semibold">Saved address book API is not yet available</p>
          <p className="text-xs text-muted-foreground">
            The backend does not currently expose saved customer address endpoints. Delivery addresses are entered and validated directly during checkout.
          </p>
        </div>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-lg">
            <MapPin className="h-5 w-5 text-accent" aria-hidden="true" />
            <span>No saved addresses</span>
          </CardTitle>
          <CardDescription>
            When you place an order at checkout, your shipping address is validated and stored with your order snapshot.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-wrap gap-3">
          <Button asChild size="sm">
            <Link to="/checkout">
              <ShoppingBag className="h-4 w-4" aria-hidden="true" />
              <span>Go to Checkout</span>
            </Link>
          </Button>
          <Button variant="outline" size="sm" asChild>
            <Link to="/account/orders">View Order Addresses</Link>
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}
