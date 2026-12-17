import * as React from "react";
import { Link } from "react-router-dom";
import { ShoppingBag } from "lucide-react";

import { Button } from "@/components/ui/button";

export function EmptyCart(): React.JSX.Element {
  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-border bg-card px-6 py-16 text-center">
      <ShoppingBag className="h-12 w-12 text-muted-foreground" aria-hidden="true" />
      <h2 className="mt-4 text-xl font-semibold text-foreground">
        Your shopping cart is empty
      </h2>
      <p className="mt-2 max-w-md text-sm text-muted-foreground">
        Explore our catalog to find products you love and add them to your cart.
      </p>
      <Button asChild className="mt-6">
        <Link to="/products">Browse Catalog</Link>
      </Button>
    </div>
  );
}
