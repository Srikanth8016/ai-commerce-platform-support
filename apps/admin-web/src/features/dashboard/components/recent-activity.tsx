import * as React from "react";
import { History } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

export function RecentActivity(): React.JSX.Element {
  return (
    <Card className="min-w-0">
      <CardHeader>
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <History className="h-4 w-4 text-accent" aria-hidden="true" />
            <CardTitle className="text-base">Recent Admin Activity</CardTitle>
          </div>
          <Badge variant="secondary">Endpoint Pending</Badge>
        </div>
        <CardDescription>
          Administrative audit trail and operational actions
        </CardDescription>
      </CardHeader>

      <CardContent>
        <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-border bg-muted/20 px-4 py-8 text-center">
          <History
            className="mb-2.5 h-8 w-8 text-muted-foreground/70"
            aria-hidden="true"
          />
          <p className="text-sm font-medium text-foreground">
            Activity feed not yet exposed by the backend
          </p>
          <p className="mt-1 max-w-md text-xs text-muted-foreground">
            There is currently no platform-wide admin audit-log endpoint in{" "}
            <code className="rounded bg-muted px-1 py-0.5">/api/v1</code>. Activity records
            are intentionally omitted rather than simulated.
          </p>
        </div>
      </CardContent>
    </Card>
  );
}
