import * as React from "react";
import { Link } from "react-router-dom";
import { Boxes, Eye } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { StockStatusBadge } from "@/features/inventory/components/stock-status-badge";
import type { InventoryResponse } from "@/features/inventory/types/inventory.types";
import { formatDateTime, formatNumber } from "@/lib/utils";

interface InventoryTableProps {
  records: InventoryResponse[];
  isLoading: boolean;
}

export function InventoryTable({
  records,
  isLoading,
}: InventoryTableProps): React.JSX.Element {
  if (isLoading) {
    return (
      <div className="space-y-3" aria-label="Loading inventory records">
        <Skeleton className="h-14 w-full" />
        <Skeleton className="h-14 w-full" />
        <Skeleton className="h-14 w-full" />
      </div>
    );
  }

  if (records.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-border bg-card py-12 text-center">
        <Boxes className="mb-3 h-10 w-10 text-muted-foreground/60" aria-hidden="true" />
        <p className="text-base font-semibold text-foreground">No inventory records found</p>
        <p className="mt-1 text-sm text-muted-foreground">
          Try clearing filters or check another warehouse code.
        </p>
      </div>
    );
  }

  return (
    <>
      {/* Mobile cards */}
      <div className="space-y-3 md:hidden">
        {records.map((record) => (
          <div
            key={record.id}
            className="space-y-2.5 rounded-xl border border-border bg-card p-4 shadow-xs"
          >
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <p className="truncate font-mono text-xs font-semibold text-foreground">
                  Product {record.product_id}
                </p>
                <Badge variant="secondary" className="mt-1">
                  {record.warehouse_code}
                </Badge>
              </div>
              <StockStatusBadge
                availableQuantity={record.available_quantity}
                reorderLevel={record.reorder_level}
              />
            </div>

            <div className="grid grid-cols-3 gap-2 text-xs text-muted-foreground">
              <span>Available: {formatNumber(record.available_quantity)}</span>
              <span>On hand: {formatNumber(record.on_hand_quantity)}</span>
              <span>Reserved: {formatNumber(record.reserved_quantity)}</span>
            </div>

            <div className="flex items-center justify-between border-t border-border pt-2.5">
              <span className="text-xs text-muted-foreground">
                Reorder: {formatNumber(record.reorder_level)}
              </span>
              <Button asChild variant="outline" size="sm">
                <Link to={`/inventory/${record.id}`}>
                  <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Details</span>
                </Link>
              </Button>
            </div>
          </div>
        ))}
      </div>

      {/* Desktop table */}
      <div className="hidden overflow-x-auto rounded-xl border border-border bg-card md:block">
        <table className="w-full border-collapse text-left text-sm">
          <thead>
            <tr className="border-b border-border bg-muted/40 text-xs font-medium text-muted-foreground">
              <th className="px-4 py-3">Product ID</th>
              <th className="px-4 py-3">Warehouse</th>
              <th className="px-4 py-3 text-right">Available</th>
              <th className="px-4 py-3 text-right">On Hand</th>
              <th className="px-4 py-3 text-right">Reserved</th>
              <th className="px-4 py-3 text-right">Reorder Level</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Updated</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {records.map((record) => (
              <tr key={record.id} className="hover:bg-muted/30">
                <td className="px-4 py-3 font-mono text-xs text-foreground">
                  {record.product_id}
                </td>
                <td className="px-4 py-3">
                  <Badge variant="secondary">{record.warehouse_code}</Badge>
                </td>
                <td className="px-4 py-3 text-right font-semibold text-foreground">
                  {formatNumber(record.available_quantity)}
                </td>
                <td className="px-4 py-3 text-right text-muted-foreground">
                  {formatNumber(record.on_hand_quantity)}
                </td>
                <td className="px-4 py-3 text-right text-muted-foreground">
                  {formatNumber(record.reserved_quantity)}
                </td>
                <td className="px-4 py-3 text-right text-muted-foreground">
                  {formatNumber(record.reorder_level)}
                </td>
                <td className="px-4 py-3">
                  <StockStatusBadge
                    availableQuantity={record.available_quantity}
                    reorderLevel={record.reorder_level}
                  />
                </td>
                <td className="px-4 py-3 text-xs text-muted-foreground">
                  {formatDateTime(record.updated_at)}
                </td>
                <td className="px-4 py-3 text-right">
                  <Button asChild variant="outline" size="sm">
                    <Link to={`/inventory/${record.id}`}>
                      <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>Manage</span>
                    </Link>
                  </Button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
