import * as React from "react";
import { Link } from "react-router-dom";
import { ArrowRight, RotateCcw } from "lucide-react";

import { Badge, type BadgeProps } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import type { Refund } from "@/features/orders/types/order.types";
import type { ReturnRequest, ReturnStatus } from "@/features/returns/types/return.types";
import { formatDate } from "@/lib/utils";

type BadgeVariant = NonNullable<BadgeProps["variant"]>;

export const RETURN_STATUS_VARIANT: Record<ReturnStatus, BadgeVariant> = {
  requested: "warning",
  approved: "secondary",
  rejected: "destructive",
  in_transit: "default",
  received: "secondary",
  inspecting: "secondary",
  approved_for_refund: "success",
  partially_completed: "warning",
  completed: "success",
  cancelled: "destructive",
};

interface ReturnCardProps {
  returnRequest: ReturnRequest;
  refund?: Refund;
}

export function ReturnCard({
  returnRequest,
  refund,
}: ReturnCardProps): React.JSX.Element {
  const totalRequestedQty = returnRequest.items.reduce(
    (sum, item) => sum + item.quantity_requested,
    0,
  );

  return (
    <Card>
      <CardContent className="flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-2">
          <div className="flex flex-wrap items-center gap-2">
            <Link
              to={`/account/returns/${returnRequest.id}`}
              className="inline-flex items-center gap-1.5 font-mono text-base font-bold text-foreground hover:text-accent"
            >
              <RotateCcw className="h-4 w-4 text-accent" aria-hidden="true" />
              <span>{returnRequest.return_number}</span>
            </Link>
            <span className="text-xs text-muted-foreground">
              &middot; Requested {formatDate(returnRequest.requested_at)}
            </span>
          </div>

          <div className="flex flex-wrap gap-2">
            <Badge
              variant={RETURN_STATUS_VARIANT[returnRequest.status]}
              className="capitalize"
            >
              Return: {returnRequest.status.replace(/_/g, " ")}
            </Badge>
            <Badge variant="secondary" className="capitalize">
              Reason: {returnRequest.return_reason.replace(/_/g, " ")}
            </Badge>
            {refund ? (
              <Badge
                variant={refund.status === "succeeded" ? "success" : "secondary"}
                className="capitalize"
              >
                Refund: {refund.status}
              </Badge>
            ) : null}
          </div>

          <p className="text-xs text-muted-foreground">
            {totalRequestedQty} {totalRequestedQty === 1 ? "item" : "items"} requested &middot;{" "}
            <Link
              to={`/account/orders/${returnRequest.order_id}`}
              className="font-medium text-accent hover:underline"
            >
              View associated order
            </Link>
          </p>
        </div>

        <Button size="sm" asChild>
          <Link to={`/account/returns/${returnRequest.id}`}>
            <span>View return details</span>
            <ArrowRight className="h-4 w-4" aria-hidden="true" />
          </Link>
        </Button>
      </CardContent>
    </Card>
  );
}
