import * as React from "react";
import { toast } from "sonner";

import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useUpdateOrderStatus } from "@/features/orders/hooks/use-order-mutations";
import {
  ALLOWED_ORDER_TRANSITIONS,
  type AdminOrderResponse,
  type OrderStatus,
} from "@/features/orders/types/order.types";
import { extractApiError } from "@/lib/api-client";

interface OrderStatusActionsProps {
  order: AdminOrderResponse;
  canManage: boolean;
}

export function OrderStatusActions({
  order,
  canManage,
}: OrderStatusActionsProps): React.JSX.Element {
  const updateMutation = useUpdateOrderStatus(order.id);
  const allowedNext = ALLOWED_ORDER_TRANSITIONS[order.status] ?? [];

  const [targetStatus, setTargetStatus] = React.useState<OrderStatus | "">("");
  const [reason, setReason] = React.useState("");
  const [notes, setNotes] = React.useState("");
  const [confirmOpen, setConfirmOpen] = React.useState(false);

  React.useEffect(() => {
    setTargetStatus(allowedNext[0] ?? "");
    setReason("");
    setNotes("");
  }, [order.id, order.status]);

  const applyTransition = async (): Promise<void> => {
    if (!targetStatus) return;
    try {
      const updated = await updateMutation.mutateAsync({
        status: targetStatus,
        reason: reason.trim() || null,
        notes: notes.trim() || null,
      });
      toast.success(`Order status updated to "${updated.status}".`);
      setConfirmOpen(false);
    } catch (error) {
      toast.error(extractApiError(error).message);
    }
  };

  const handleSubmit = (event: React.FormEvent): void => {
    event.preventDefault();
    if (!targetStatus) return;
    if (targetStatus === "cancelled" || targetStatus === "delivered") {
      setConfirmOpen(true);
      return;
    }
    void applyTransition();
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">Order Lifecycle &amp; Status</CardTitle>
        <CardDescription>
          Allowed transitions enforced by backend state machine
        </CardDescription>
      </CardHeader>

      <CardContent>
        {!canManage ? (
          <p className="text-sm text-muted-foreground">
            Requires <code className="rounded bg-muted px-1 py-0.5 text-xs">orders:manage</code>{" "}
            permission to update order status.
          </p>
        ) : allowedNext.length === 0 ? (
          <p className="text-sm text-muted-foreground">
            Order is in terminal status (<strong>{order.status}</strong>). No further
            transitions are permitted.
          </p>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="next-order-status">Next status</Label>
              <select
                id="next-order-status"
                value={targetStatus}
                onChange={(e) => setTargetStatus(e.target.value as OrderStatus)}
                className="flex h-10 w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground focus-visible:border-accent"
              >
                {allowedNext.map((statusOption) => (
                  <option key={statusOption} value={statusOption}>
                    {statusOption.charAt(0).toUpperCase() + statusOption.slice(1)}
                  </option>
                ))}
              </select>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="status-reason">Reason (optional)</Label>
              <Input
                id="status-reason"
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                placeholder="e.g., Payment verified / Customer requested cancellation"
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="status-notes">Internal notes (optional)</Label>
              <textarea
                id="status-notes"
                rows={2}
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                className="flex w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground focus-visible:border-accent"
                placeholder="Recorded in internal order status history"
              />
            </div>

            <Button
              type="submit"
              variant={targetStatus === "cancelled" ? "destructive" : "default"}
              disabled={updateMutation.isPending || !targetStatus}
              className="w-full"
            >
              {updateMutation.isPending
                ? "Updating..."
                : targetStatus === "cancelled"
                  ? "Cancel Order"
                  : `Mark as ${targetStatus}`}
            </Button>
          </form>
        )}
      </CardContent>

      <ConfirmDialog
        open={confirmOpen}
        onOpenChange={setConfirmOpen}
        title={
          targetStatus === "cancelled"
            ? `Cancel order ${order.order_number}?`
            : `Mark order ${order.order_number} as ${targetStatus}?`
        }
        description={
          targetStatus === "cancelled"
            ? "Cancelling this order releases active inventory reservations. Refunds are not automatically issued and must be handled via the Refunds workflow if payment was captured."
            : `Confirm transitioning order ${order.order_number} from "${order.status}" to "${targetStatus}".`
        }
        confirmLabel={targetStatus === "cancelled" ? "Confirm Cancellation" : "Confirm"}
        variant={targetStatus === "cancelled" ? "destructive" : "default"}
        isPending={updateMutation.isPending}
        onConfirm={applyTransition}
      />
    </Card>
  );
}
