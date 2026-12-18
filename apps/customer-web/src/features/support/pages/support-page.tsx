import * as React from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, LifeBuoy, Package, RotateCcw } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export function SupportPage(): React.JSX.Element {
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-border pb-5">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
            Support Tickets
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            View and manage customer support requests.
          </p>
        </div>

        <Button type="button" size="sm" disabled aria-disabled="true">
          New Ticket (Unavailable)
        </Button>
      </div>

      <div
        role="status"
        className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-foreground"
      >
        <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-warning" aria-hidden="true" />
        <div className="space-y-1">
          <p className="font-semibold">Support ticket API is not yet enabled on the backend</p>
          <p className="text-xs text-muted-foreground">
            The backend does not currently expose customer support ticket endpoints. Ticket creation and replies are disabled rather than simulated.
          </p>
        </div>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-lg">
            <LifeBuoy className="h-5 w-5 text-accent" aria-hidden="true" />
            <span>Self-Service Support Options</span>
          </CardTitle>
          <CardDescription>
            Track orders, request returns, or check refund status directly from your account.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-wrap gap-3">
          <Button variant="outline" size="sm" asChild>
            <Link to="/account/orders">
              <Package className="h-4 w-4" aria-hidden="true" />
              <span>Order History &amp; Tracking</span>
            </Link>
          </Button>
          <Button variant="outline" size="sm" asChild>
            <Link to="/account/returns">
              <RotateCcw className="h-4 w-4" aria-hidden="true" />
              <span>Returns &amp; Refunds</span>
            </Link>
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}
