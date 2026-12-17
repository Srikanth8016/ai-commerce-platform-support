import * as React from "react";

import { Badge } from "@/components/ui/badge";

export function OrderStatusBadge({ status }: { status: string }): React.JSX.Element {
  const variant = (() => {
    switch (status.toLowerCase()) {
      case "delivered":
      case "confirmed":
      case "paid":
      case "fulfilled":
        return "success";
      case "pending":
      case "processing":
      case "authorized":
      case "partially_fulfilled":
      case "ready_to_ship":
      case "packed":
        return "warning";
      case "cancelled":
      case "failed":
      case "refunded":
      case "delivery_failed":
        return "destructive";
      default:
        return "secondary";
    }
  })();

  return <Badge variant={variant}>{status.replace(/_/g, " ")}</Badge>;
}
