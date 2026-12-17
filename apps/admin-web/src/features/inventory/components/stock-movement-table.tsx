import * as React from "react";
import { History } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import type { InventoryTransactionResponse } from "@/features/inventory/types/inventory.types";
import { formatDateTime } from "@/lib/utils";

interface StockMovementTableProps {
  movements: InventoryTransactionResponse[];
  isLoading: boolean;
}

export function StockMovementTable({
  movements,
  isLoading,
}: StockMovementTableProps): React.JSX.Element {
  if (isLoading) {
    return (
      <div className="space-y-2.5" aria-label="Loading stock movements">
        <Skeleton className="h-10 w-full" />
        <Skeleton className="h-10 w-full" />
      </div>
    );
  }

  if (movements.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-border py-8 text-center">
        <History className="mb-2 h-8 w-8 text-muted-foreground/60" aria-hidden="true" />
        <p className="text-sm font-medium text-foreground">No stock movements recorded</p>
        <p className="mt-1 text-xs text-muted-foreground">
          Stock receipts, adjustments, reservations, and returns will appear here.
        </p>
      </div>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse text-left text-sm">
        <thead>
          <tr className="border-b border-border text-xs font-medium text-muted-foreground">
            <th className="py-2.5 pr-4">Type</th>
            <th className="py-2.5 pr-4 text-right">Qty</th>
            <th className="py-2.5 pr-4">Reason</th>
            <th className="py-2.5 pr-4">Reference</th>
            <th className="py-2.5">Timestamp</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {movements.map((tx) => (
            <tr key={tx.id} className="hover:bg-muted/30">
              <td className="py-3 pr-4">
                <Badge variant="secondary">{tx.transaction_type}</Badge>
              </td>
              <td
                className={
                  tx.quantity >= 0
                    ? "py-3 pr-4 text-right font-semibold text-emerald-700"
                    : "py-3 pr-4 text-right font-semibold text-destructive"
                }
              >
                {tx.quantity > 0 ? `+${tx.quantity}` : tx.quantity}
              </td>
              <td className="py-3 pr-4 text-foreground">{tx.reason || "—"}</td>
              <td className="py-3 pr-4 font-mono text-xs text-muted-foreground">
                {tx.reference_type || tx.reference_id
                  ? `${tx.reference_type ?? ""}${tx.reference_id ? `:${tx.reference_id}` : ""}`
                  : "—"}
              </td>
              <td className="py-3 text-xs text-muted-foreground">
                {formatDateTime(tx.created_at)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
