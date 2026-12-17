import * as React from "react";
import { CalendarClock, TrendingUp } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

export function SalesChart(): React.JSX.Element {
  return (
    <Card className="min-w-0">
      <CardHeader>
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <TrendingUp className="h-4 w-4 text-accent" aria-hidden="true" />
            <CardTitle className="text-base">Sales &amp; Revenue Over Time</CardTitle>
          </div>
          <Badge variant="secondary">Endpoint Pending</Badge>
        </div>
        <CardDescription>
          Daily, weekly, and monthly revenue trends
        </CardDescription>
      </CardHeader>

      <CardContent>
        <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-border bg-muted/20 px-4 py-8 text-center">
          <CalendarClock
            className="mb-2.5 h-8 w-8 text-muted-foreground/70"
            aria-hidden="true"
          />
          <p className="text-sm font-medium text-foreground">
            Time-series analytics endpoint not yet available
          </p>
          <p className="mt-1 max-w-md text-xs text-muted-foreground">
            The backend currently provides aggregate totals via{" "}
            <code className="rounded bg-muted px-1 py-0.5">/api/v1/admin/orders/summary</code>{" "}
            without date-bucketed sales history. Time-series charts will activate once the
            backend analytics module is added.
          </p>
        </div>
      </CardContent>
    </Card>
  );
}
