import * as React from "react";
import { toast } from "sonner";

import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  useApproveReturn,
  useCompleteReturn,
  useInspectReturn,
  useIssueRefundForReturn,
  useReceiveReturn,
  useRejectReturn,
} from "@/features/returns/hooks/use-return-mutations";
import type {
  ReturnItemCondition,
  ReturnRequestResponse,
} from "@/features/returns/types/return.types";
import { extractApiError } from "@/lib/api-client";

interface ReturnWorkflowPanelProps {
  returnRequest: ReturnRequestResponse;
  canManageReturns: boolean;
  canIssueRefunds: boolean;
}

export function ReturnWorkflowPanel({
  returnRequest,
  canManageReturns,
  canIssueRefunds,
}: ReturnWorkflowPanelProps): React.JSX.Element {
  const approveMutation = useApproveReturn(returnRequest.id);
  const rejectMutation = useRejectReturn(returnRequest.id);
  const receiveMutation = useReceiveReturn(returnRequest.id);
  const inspectMutation = useInspectReturn(returnRequest.id);
  const completeMutation = useCompleteReturn(returnRequest.id);
  const issueRefundMutation = useIssueRefundForReturn(returnRequest.id);

  const [rejectReason, setRejectReason] = React.useState("");
  const [notes, setNotes] = React.useState("");
  const [inspectCondition, setInspectCondition] =
    React.useState<ReturnItemCondition>("sellable");
  const [refundReason, setRefundReason] = React.useState("");
  const [confirmAction, setConfirmAction] = React.useState<
    "reject" | "refund" | "complete" | null
  >(null);

  const status = returnRequest.status;
  const anyPending =
    approveMutation.isPending ||
    rejectMutation.isPending ||
    receiveMutation.isPending ||
    inspectMutation.isPending ||
    completeMutation.isPending ||
    issueRefundMutation.isPending;

  const handleApprove = async (): Promise<void> => {
    try {
      await approveMutation.mutateAsync({ notes: notes.trim() || null });
      toast.success("Return request approved.");
      setNotes("");
    } catch (error) {
      toast.error(extractApiError(error).message);
    }
  };

  const handleReject = async (): Promise<void> => {
    if (rejectReason.trim().length < 3) {
      toast.error("Rejection reason must be at least 3 characters.");
      return;
    }
    try {
      await rejectMutation.mutateAsync({
        rejection_reason: rejectReason.trim(),
        notes: notes.trim() || null,
      });
      toast.success("Return request rejected.");
      setConfirmAction(null);
      setRejectReason("");
      setNotes("");
    } catch (error) {
      toast.error(extractApiError(error).message);
    }
  };

  const handleReceive = async (): Promise<void> => {
    try {
      await receiveMutation.mutateAsync({ notes: notes.trim() || null });
      toast.success("Return marked as physically received.");
      setNotes("");
    } catch (error) {
      toast.error(extractApiError(error).message);
    }
  };

  const handleInspect = async (): Promise<void> => {
    try {
      await inspectMutation.mutateAsync({
        items: returnRequest.items.map((item) => ({
          order_item_id: item.order_item_id,
          quantity_accepted: item.quantity_received || item.quantity_approved,
          quantity_rejected: 0,
          condition: inspectCondition,
          inspection_notes: notes.trim() || null,
        })),
        notes: notes.trim() || null,
      });
      toast.success("Return inspection recorded.");
      setNotes("");
    } catch (error) {
      toast.error(extractApiError(error).message);
    }
  };

  const handleComplete = async (): Promise<void> => {
    try {
      await completeMutation.mutateAsync({ notes: notes.trim() || null });
      toast.success("Return marked as completed.");
      setConfirmAction(null);
    } catch (error) {
      toast.error(extractApiError(error).message);
    }
  };

  const handleIssueRefund = async (): Promise<void> => {
    try {
      const idempotencyKey = `ret-${returnRequest.id}-${Date.now()}`;
      const refund = await issueRefundMutation.mutateAsync({
        idempotency_key: idempotencyKey,
        reason: refundReason.trim() || null,
      });
      toast.success(`Refund ${refund.refund_number} initiated (${refund.status}).`);
      setConfirmAction(null);
    } catch (error) {
      toast.error(extractApiError(error).message);
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">Return Decision &amp; Fulfilment Workflow</CardTitle>
        <CardDescription>
          Stepwise backend state transitions (approval, receipt, inspection, refund)
        </CardDescription>
      </CardHeader>

      <CardContent className="space-y-4">
        {!canManageReturns && !canIssueRefunds ? (
          <p className="text-sm text-muted-foreground">
            Requires <code className="rounded bg-muted px-1 py-0.5 text-xs">returns:manage</code>{" "}
            or <code className="rounded bg-muted px-1 py-0.5 text-xs">refunds:issue</code>{" "}
            permission to act on this return.
          </p>
        ) : (
          <>
            {canManageReturns && status === "requested" ? (
              <div className="space-y-3">
                <div className="space-y-1.5">
                  <Label htmlFor="ret-notes">Notes (optional)</Label>
                  <Input
                    id="ret-notes"
                    value={notes}
                    onChange={(e) => setNotes(e.target.value)}
                    placeholder="Internal decision notes"
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="ret-reject-reason">
                    Rejection reason (required to reject)
                  </Label>
                  <Input
                    id="ret-reject-reason"
                    value={rejectReason}
                    onChange={(e) => setRejectReason(e.target.value)}
                    placeholder="e.g., Return window expired"
                  />
                </div>
                <div className="flex flex-wrap gap-2">
                  <Button
                    type="button"
                    disabled={anyPending}
                    onClick={() => void handleApprove()}
                  >
                    {approveMutation.isPending ? "Approving..." : "Approve Return"}
                  </Button>
                  <Button
                    type="button"
                    variant="destructive"
                    disabled={anyPending}
                    onClick={() => setConfirmAction("reject")}
                  >
                    Reject Return
                  </Button>
                </div>
              </div>
            ) : null}

            {canManageReturns && (status === "approved" || status === "in_transit") ? (
              <div className="space-y-3">
                <div className="space-y-1.5">
                  <Label htmlFor="ret-receive-notes">Warehouse receipt notes</Label>
                  <Input
                    id="ret-receive-notes"
                    value={notes}
                    onChange={(e) => setNotes(e.target.value)}
                    placeholder="Package received at warehouse"
                  />
                </div>
                <Button
                  type="button"
                  disabled={anyPending}
                  onClick={() => void handleReceive()}
                >
                  {receiveMutation.isPending ? "Saving..." : "Mark Physically Received"}
                </Button>
              </div>
            ) : null}

            {canManageReturns && (status === "received" || status === "inspecting") ? (
              <div className="space-y-3">
                <div className="space-y-1.5">
                  <Label htmlFor="ret-condition">Inspected item condition</Label>
                  <select
                    id="ret-condition"
                    value={inspectCondition}
                    onChange={(e) =>
                      setInspectCondition(e.target.value as ReturnItemCondition)
                    }
                    className="flex h-10 w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground"
                  >
                    <option value="unopened">Unopened</option>
                    <option value="sellable">Sellable</option>
                    <option value="opened">Opened</option>
                    <option value="damaged">Damaged</option>
                    <option value="defective">Defective</option>
                    <option value="missing_parts">Missing Parts</option>
                    <option value="unsellable">Unsellable</option>
                  </select>
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="ret-inspect-notes">Inspection notes</Label>
                  <Input
                    id="ret-inspect-notes"
                    value={notes}
                    onChange={(e) => setNotes(e.target.value)}
                    placeholder="Verified serial number and packaging"
                  />
                </div>
                <Button
                  type="button"
                  disabled={anyPending}
                  onClick={() => void handleInspect()}
                >
                  {inspectMutation.isPending ? "Submitting..." : "Submit Inspection"}
                </Button>
              </div>
            ) : null}

            {(status === "approved_for_refund" || status === "partially_completed") && (
              <div className="space-y-3">
                {canIssueRefunds ? (
                  <div className="space-y-2 rounded-lg border border-border bg-muted/30 p-3">
                    <Label htmlFor="ret-refund-reason">Refund reason (optional)</Label>
                    <Input
                      id="ret-refund-reason"
                      value={refundReason}
                      onChange={(e) => setRefundReason(e.target.value)}
                      placeholder="Backend-calculated refund for inspected return"
                    />
                    <Button
                      type="button"
                      disabled={anyPending}
                      onClick={() => setConfirmAction("refund")}
                    >
                      {issueRefundMutation.isPending
                        ? "Issuing Refund..."
                        : "Issue Backend-Calculated Refund"}
                    </Button>
                  </div>
                ) : null}

                {canManageReturns ? (
                  <Button
                    type="button"
                    variant="outline"
                    disabled={anyPending}
                    onClick={() => setConfirmAction("complete")}
                  >
                    Complete Return
                  </Button>
                ) : null}
              </div>
            )}

            {(status === "rejected" ||
              status === "completed" ||
              status === "cancelled") && (
              <p className="text-sm text-muted-foreground">
                Return is in terminal status (<strong>{status}</strong>).
              </p>
            )}
          </>
        )}
      </CardContent>

      <ConfirmDialog
        open={confirmAction === "reject"}
        onOpenChange={(open) => {
          if (!open) setConfirmAction(null);
        }}
        title="Reject return request?"
        description={`Confirm rejecting ${returnRequest.return_number} with reason: "${rejectReason}".`}
        confirmLabel="Confirm Rejection"
        isPending={rejectMutation.isPending}
        onConfirm={handleReject}
      />

      <ConfirmDialog
        open={confirmAction === "refund"}
        onOpenChange={(open) => {
          if (!open) setConfirmAction(null);
        }}
        title="Issue financial refund?"
        description={`Confirm issuing the backend-calculated refund for ${returnRequest.return_number} via the configured payment provider.`}
        confirmLabel="Issue Refund"
        variant="default"
        isPending={issueRefundMutation.isPending}
        onConfirm={handleIssueRefund}
      />

      <ConfirmDialog
        open={confirmAction === "complete"}
        onOpenChange={(open) => {
          if (!open) setConfirmAction(null);
        }}
        title="Complete return?"
        description={`Mark ${returnRequest.return_number} as completed.`}
        confirmLabel="Complete Return"
        variant="default"
        isPending={completeMutation.isPending}
        onConfirm={handleComplete}
      />
    </Card>
  );
}
