import * as React from "react";

import { Badge } from "@/components/ui/badge";

export function PaymentStatusBadge({ status }: { status: string }): React.JSX.Element {
  const variant = (() => {
    switch (status.toLowerCase()) {
      case "captured":
      case "paid":
      case "succeeded":
        return "success";
      case "created":
      case "pending":
      case "requires_action":
      case "authorized":
      case "processing":
        return "warning";
      case "failed":
      case "cancelled":
      case "refunded":
      case "partially_refunded":
        return "destructive";
      default:
        return "secondary";
    }
  })();

  return <Badge variant={variant}>{status.replace(/_/g, " ")}</Badge>;
}
