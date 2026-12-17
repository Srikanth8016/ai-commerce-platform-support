import * as React from "react";
import { Link, useParams } from "react-router-dom";
import {
  AlertCircle,
  ArrowLeft,
  ChevronLeft,
  ChevronRight,
  SlidersHorizontal,
} from "lucide-react";
import { toast } from "sonner";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/features/auth/hooks/use-auth";
import { StockAdjustmentDialog } from "@/features/inventory/components/stock-adjustment-dialog";
import { StockMovementTable } from "@/features/inventory/components/stock-movement-table";
import { StockStatusBadge } from "@/features/inventory/components/stock-status-badge";
import {
  useInventoryDetail,
  useInventoryTransactions,
} from "@/features/inventory/hooks/use-inventory";
import { useUpdateInventorySettings } from "@/features/inventory/hooks/use-inventory-mutations";
import { useProductDetail } from "@/features/products/hooks/use-product-detail";
import { extractApiError } from "@/lib/api-client";
import { formatDateTime, formatNumber } from "@/lib/utils";

export function InventoryDetailPage(): React.JSX.Element {
  const { inventoryId = "" } = useParams<{ inventoryId: string }>();
  const { hasPermission } = useAuth();
  const canManage = hasPermission("inventory:manage");

  const [txPage, setTxPage] = React.useState(1);
  const [adjustOpen, setAdjustOpen] = React.useState(false);
  const [reorderInput, setReorderInput] = React.useState<string>("");

  const detailQuery = useInventoryDetail(inventoryId);
  const productQuery = useProductDetail(detailQuery.data?.product_id);
  const transactionsQuery = useInventoryTransactions(inventoryId, txPage, 10);
  const updateSettingsMutation = useUpdateInventorySettings(inventoryId);

  React.useEffect(() => {
    if (detailQuery.data) {
      setReorderInput(String(detailQuery.data.reorder_level));
    }
  }, [detailQuery.data]);

  const handleSaveThreshold = async (event: React.FormEvent): Promise<void> => {
    event.preventDefault();
    const parsed = Number(reorderInput);
    if (!Number.isInteger(parsed) || parsed < 0) {
      toast.error("Reorder level must be a non-negative whole number.");
      return;
    }
    try {
      await updateSettingsMutation.mutateAsync({ reorder_level: parsed });
      toast.success("Reorder threshold updated.");
    } catch (error) {
      toast.error(extractApiError(error).message);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <Button asChild variant="ghost" size="sm" className="-ml-2 mb-2">
          <Link to="/inventory">
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>Back to Inventory</span>
          </Link>
        </Button>
      </div>

      {detailQuery.isLoading ? (
        <div className="space-y-4">
          <Skeleton className="h-10 w-64" />
          <Skeleton className="h-48 w-full" />
        </div>
      ) : detailQuery.isError || !detailQuery.data ? (
        <div className="flex items-center gap-2 rounded-xl border border-destructive/30 bg-red-50/60 p-4 text-sm text-destructive">
          <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>Inventory record not found or failed to load.</span>
        </div>
      ) : (
        <>
          <div className="flex flex-col gap-4 border-b border-border pb-6 sm:flex-row sm:items-center sm:justify-between">
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="text-2xl font-bold tracking-tight text-foreground">
                  {productQuery.data?.name ?? `Product ${detailQuery.data.product_id}`}
                </h1>
                <Badge variant="secondary">{detailQuery.data.warehouse_code}</Badge>
                <StockStatusBadge
                  availableQuantity={detailQuery.data.available_quantity}
                  reorderLevel={detailQuery.data.reorder_level}
                />
              </div>
              <p className="text-xs text-muted-foreground">
                {productQuery.data ? `SKU: ${productQuery.data.sku} · ` : ""}
                Last updated: {formatDateTime(detailQuery.data.updated_at)}
              </p>
            </div>

            {canManage ? (
              <Button type="button" onClick={() => setAdjustOpen(true)}>
                <SlidersHorizontal className="h-4 w-4" aria-hidden="true" />
                <span>Adjust / Receive Stock</span>
              </Button>
            ) : null}
          </div>

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Available Stock</CardDescription>
                <CardTitle className="text-2xl">
                  {formatNumber(detailQuery.data.available_quantity)}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>On-Hand Quantity</CardDescription>
                <CardTitle className="text-2xl">
                  {formatNumber(detailQuery.data.on_hand_quantity)}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Reserved Quantity</CardDescription>
                <CardTitle className="text-2xl">
                  {formatNumber(detailQuery.data.reserved_quantity)}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Reorder Threshold</CardDescription>
                <CardTitle className="text-2xl">
                  {formatNumber(detailQuery.data.reorder_level)}
                </CardTitle>
              </CardHeader>
            </Card>
          </div>

          {canManage ? (
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Reorder Threshold Setting</CardTitle>
                <CardDescription>
                  Update low-stock alert threshold via PATCH /api/v1/inventory/
                  {detailQuery.data.id}
                </CardDescription>
              </CardHeader>
              <CardContent>
                <form
                  onSubmit={handleSaveThreshold}
                  className="flex flex-wrap items-end gap-3"
                >
                  <div className="space-y-1.5">
                    <Label htmlFor="reorder-level">Reorder level</Label>
                    <Input
                      id="reorder-level"
                      type="number"
                      min={0}
                      value={reorderInput}
                      onChange={(e) => setReorderInput(e.target.value)}
                      className="w-40"
                    />
                  </div>
                  <Button
                    type="submit"
                    variant="outline"
                    disabled={updateSettingsMutation.isPending}
                  >
                    {updateSettingsMutation.isPending ? "Saving..." : "Update Threshold"}
                  </Button>
                </form>
              </CardContent>
            </Card>
          ) : null}

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Stock Movement History</CardTitle>
              <CardDescription>
                Immutable ledger transactions for this inventory record
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {transactionsQuery.isError ? (
                <p className="text-sm text-destructive">
                  Failed to load stock movement history.
                </p>
              ) : (
                <>
                  <StockMovementTable
                    movements={transactionsQuery.data?.items ?? []}
                    isLoading={transactionsQuery.isLoading}
                  />
                  {transactionsQuery.data && transactionsQuery.data.total_pages > 1 ? (
                    <div className="flex items-center justify-between border-t border-border pt-3 text-xs text-muted-foreground">
                      <span>
                        Page {transactionsQuery.data.page} of{" "}
                        {transactionsQuery.data.total_pages}
                      </span>
                      <div className="flex items-center gap-2">
                        <Button
                          type="button"
                          variant="outline"
                          size="sm"
                          disabled={txPage <= 1}
                          onClick={() => setTxPage((p) => Math.max(1, p - 1))}
                        >
                          <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
                          <span>Prev</span>
                        </Button>
                        <Button
                          type="button"
                          variant="outline"
                          size="sm"
                          disabled={txPage >= transactionsQuery.data.total_pages}
                          onClick={() => setTxPage((p) => p + 1)}
                        >
                          <span>Next</span>
                          <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
                        </Button>
                      </div>
                    </div>
                  ) : null}
                </>
              )}
            </CardContent>
          </Card>

          <StockAdjustmentDialog
            open={adjustOpen}
            onOpenChange={setAdjustOpen}
            inventoryId={detailQuery.data.id}
            warehouseCode={detailQuery.data.warehouse_code}
            currentOnHand={detailQuery.data.on_hand_quantity}
          />
        </>
      )}
    </div>
  );
}
