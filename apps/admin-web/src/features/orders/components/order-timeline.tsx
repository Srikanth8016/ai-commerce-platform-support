import * as React from "react";
import { History } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { OrderStatusHistoryResponse } from "@/features/orders/types/order.types";
import { formatDateTime } from "@/lib/utils";

interface OrderTimelineProps {
  history: OrderStatusHistoryResponse[];
}

export function OrderTimeline({ history }: OrderTimelineProps): React.JSX.Element {
  return (
    <Card>
      <CardHeader>
        <div className="flex items-center gap-2">
          <History className="h-4 w-4 text-accent" aria-hidden="true" />
          <CardTitle className="text-base">Status Audit History</CardTitle>
        </div>
        <CardDescription>Immutable order lifecycle transitions and notes</CardDescription>
      </CardHeader>
      <CardContent>
        {history.length === 0 ? (
          <p className="text-sm text-muted-foreground">No status transitions recorded.</p>
        ) : (
          <ol className="space-y-4">
            {history.map((entry) => (
              <li
                key={entry.id}
                className="relative border-l-2 border-border pl-4 pb-1 last:pb-0"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5 text-sm font-medium text-foreground">
                    {entry.previous_status ? (
                      <>
                        <Badge variant="secondary">{entry.previous_status}</Badge>
                        <span className="text-muted-foreground">→</span>
                      </>
                    ) : null}
                    <Badge variant="default">{entry.new_status}</Badge>
                  </div>
                  <span className="text-xs text-muted-foreground">
                    {formatDateTime(entry.created_at)}
                  </span>
                </div>
                {entry.reason ? (
                  <p className="mt-1 text-xs text-foreground">Reason: {entry.reason}</p>
                ) : null}
                {entry.notes ? (
                  <p className="mt-0.5 text-xs text-muted-foreground">
                    Internal note: {entry.notes}
                  </p>
                ) : null}
              </li>
            ))}
          </ol>
        )}
      </CardContent>
    </Card>
  );
}
