import * as React from "react";

import { Badge } from "@/components/ui/badge";

interface StockStatusBadgeProps {
  availableQuantity: number;
  reorderLevel: number;
}

export function StockStatusBadge({
  availableQuantity,
  reorderLevel,
}: StockStatusBadgeProps): React.JSX.Element {
  if (availableQuantity <= 0) {
    return <Badge variant="destructive">Out of Stock</Badge>;
  }
  if (availableQuantity <= reorderLevel) {
    return <Badge variant="warning">Low Stock</Badge>;
  }
  return <Badge variant="success">In Stock</Badge>;
}
