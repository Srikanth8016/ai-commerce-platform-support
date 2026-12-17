import * as React from "react";
import { Link } from "react-router-dom";
import { Receipt } from "lucide-react";

import { Badge, type BadgeProps } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { Refund } from "@/features/orders/types/order.types";
import { formatDate, formatPrice } from "@/lib/utils";

type BadgeVariant = NonNullable<BadgeProps["variant"]>;

const REFUND_STATUS_VARIANT: Record<string, BadgeVariant> = {
  pending: "warning",
  processing: "secondary",
  succeeded: "success",
  failed: "destructive",
  cancelled: "destructive",
};

interface RefundStatusCardProps {
  refunds: Refund[];
  emptyMessage?: string;
}

export function RefundStatusCard({
  refunds,
  emptyMessage = "No refunds have been issued for this return yet.",
}: RefundStatusCardProps): React.JSX.Element {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-lg">
          <Receipt className="h-5 w-5 text-accent" aria-hidden="true" />
          <span>Refund Details</span>
        </CardTitle>
      </CardHeader>
      <CardContent>
        {refunds.length === 0 ? (
          <p className="text-sm text-muted-foreground">{emptyMessage}</p>
        ) : (
          <div className="space-y-4">
            {refunds.map((refund) => (
              <div
                key={refund.id}
                className="space-y-2 rounded-lg border border-border p-3.5 text-sm"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-mono font-semibold text-foreground">
                    {refund.refund_number}
                  </span>
                  <Badge
                    variant={REFUND_STATUS_VARIANT[refund.status] ?? "secondary"}
                    className="capitalize"
                  >
                    {refund.status}
                  </Badge>
                </div>

                <div className="flex items-center justify-between">
                  <span className="text-muted-foreground">Amount</span>
                  <span className="font-bold text-foreground">
                    {formatPrice(refund.amount, refund.currency)} ({refund.currency})
                  </span>
                </div>

                <div className="flex items-center justify-between text-xs text-muted-foreground">
                  <span>Requested</span>
                  <span>{formatDate(refund.requested_at)}</span>
                </div>

                {refund.processed_at ? (
                  <div className="flex items-center justify-between text-xs text-muted-foreground">
                    <span>Processed</span>
                    <span>{formatDate(refund.processed_at)}</span>
                  </div>
                ) : null}

                {refund.provider_refund_id ? (
                  <div className="flex items-center justify-between text-xs text-muted-foreground">
                    <span>Reference</span>
                    <span className="font-mono text-foreground">
                      {refund.provider_refund_id}
                    </span>
                  </div>
                ) : null}

                <div className="pt-1 text-xs">
                  <Link
                    to={`/account/orders/${refund.order_id}`}
                    className="font-medium text-accent hover:underline"
                  >
                    View related order
                  </Link>
                </div>
              </div>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
