import * as React from "react";
import { CheckCircle2, ShieldAlert, XCircle } from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { ApprovalStatusBadge } from "@/features/approvals/components/approval-badges";
import { useApprovalDecisionMutation } from "@/features/approvals/hooks/use-approvals";
import type { ApprovalRequestDetail } from "@/features/approvals/types/approval.types";
import { useAuth } from "@/features/auth/hooks/use-auth";
import type { PermissionName } from "@/features/auth/types/auth.types";
import { formatDateTime } from "@/lib/utils";

interface ApprovalDecisionPanelProps {
  approval: ApprovalRequestDetail;
}

function getRequiredPermissionForAction(actionType: string): PermissionName {
  switch (actionType) {
    case "refund_request":
      return "refunds:issue";
    case "order_cancellation":
      return "orders:manage";
    case "return_approval":
      return "returns:manage";
    case "inventory_adjustment":
      return "inventory:manage";
    case "customer_account_change":
      return "admin:users:manage";
    default:
      return "admin:dashboard:read";
  }
}

export function ApprovalDecisionPanel({
  approval,
}: ApprovalDecisionPanelProps): React.JSX.Element {
  const { user, hasPermission } = useAuth();
  const decisionMutation = useApprovalDecisionMutation(approval.approval_id);

  const [notes, setNotes] = React.useState("");
  const [rejectionReason, setRejectionReason] = React.useState("");
  const [validationError, setValidationError] = React.useState<string | null>(null);
  const [confirmApproveOpen, setConfirmApproveOpen] = React.useState(false);

  const isExpired =
    approval.status === "expired" ||
    (approval.expires_at !== null &&
      new Date(approval.expires_at).getTime() <= Date.now());

  const requiredPerm = getRequiredPermissionForAction(approval.action_type);
  const canDecide =
    (user?.roles.includes("admin") ?? false) ||
    hasPermission(requiredPerm) ||
    hasPermission("admin:dashboard:read");

  const isSelfRequested =
    user !== null &&
    (approval.agent_name === user.email || approval.agent_name === user.id);

  const handleConfirmApprove = async (): Promise<void> => {
    setValidationError(null);
    try {
      await decisionMutation.mutateAsync({
        decision: "approve",
        notes: notes.trim() || undefined,
        expected_version: approval.version,
      });
      setConfirmApproveOpen(false);
    } catch {
      // Handled by useApprovalDecisionMutation onError
    }
  };

  const handleReject = async (): Promise<void> => {
    if (!rejectionReason.trim()) {
      setValidationError("A rejection reason is required when rejecting a request.");
      return;
    }
    setValidationError(null);
    try {
      await decisionMutation.mutateAsync({
        decision: "reject",
        reason: rejectionReason.trim(),
        notes: notes.trim() || undefined,
        expected_version: approval.version,
      });
    } catch {
      // Handled by useApprovalDecisionMutation onError
    }
  };

  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <CardTitle className="text-base">Approval Decision</CardTitle>
            <CardDescription>
              Approving authorizes the requested action; execution status is tracked
              separately.
            </CardDescription>
          </div>
          <ApprovalStatusBadge status={isExpired ? "expired" : approval.status} />
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        {approval.status === "approved" || approval.status === "rejected" ? (
          <dl className="grid gap-3 rounded-lg border border-border bg-muted/20 p-4 text-sm sm:grid-cols-2">
            <div>
              <dt className="text-xs font-medium text-muted-foreground">Reviewer</dt>
              <dd className="mt-0.5 text-foreground">
                {approval.reviewer_name || approval.reviewer_id || "—"}
              </dd>
            </div>
            <div>
              <dt className="text-xs font-medium text-muted-foreground">
                Decision Timestamp
              </dt>
              <dd className="mt-0.5 text-foreground">
                {formatDateTime(approval.decided_at)}
              </dd>
            </div>
            {approval.decision_reason ? (
              <div className="sm:col-span-2">
                <dt className="text-xs font-medium text-muted-foreground">
                  Decision Reason
                </dt>
                <dd className="mt-0.5 text-foreground">{approval.decision_reason}</dd>
              </div>
            ) : null}
            {approval.reviewer_notes ? (
              <div className="sm:col-span-2">
                <dt className="text-xs font-medium text-muted-foreground">
                  Reviewer Notes
                </dt>
                <dd className="mt-0.5 text-foreground">{approval.reviewer_notes}</dd>
              </div>
            ) : null}
          </dl>
        ) : isExpired ? (
          <div className="rounded-lg border border-border bg-muted/20 p-4 text-xs text-muted-foreground">
            This approval request has expired ({formatDateTime(approval.expires_at)})
            and can no longer be approved or rejected.
          </div>
        ) : !canDecide || isSelfRequested ? (
          <div className="flex items-start gap-2.5 rounded-lg border border-amber-200 bg-amber-50/40 p-4 text-xs text-foreground">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-warning" aria-hidden="true" />
            <span>
              {isSelfRequested
                ? "Self-approval is blocked by governance policy."
                : `Your account lacks the required permission (${requiredPerm}) to approve or reject this request.`}
            </span>
          </div>
        ) : (
          <div className="space-y-4">
            <div className="space-y-1.5">
              <label
                htmlFor="reviewer-notes"
                className="text-xs font-medium text-foreground"
              >
                Reviewer Notes (Optional)
              </label>
              <textarea
                id="reviewer-notes"
                rows={2}
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Add audit notes for this decision..."
                className="w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground placeholder:text-muted-foreground"
              />
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="rejection-reason"
                className="text-xs font-medium text-foreground"
              >
                Rejection Reason (Required if rejecting)
              </label>
              <textarea
                id="rejection-reason"
                rows={2}
                value={rejectionReason}
                onChange={(e) => setRejectionReason(e.target.value)}
                placeholder="Explain why this agent request is rejected..."
                className="w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground placeholder:text-muted-foreground"
              />
            </div>

            {validationError ? (
              <p role="alert" className="text-xs font-medium text-destructive">
                {validationError}
              </p>
            ) : null}

            <div className="flex flex-wrap items-center gap-3">
              <Button
                type="button"
                disabled={decisionMutation.isPending}
                onClick={() => setConfirmApproveOpen(true)}
              >
                <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                <span>Approve Request</span>
              </Button>
              <Button
                type="button"
                variant="destructive"
                disabled={decisionMutation.isPending}
                onClick={() => void handleReject()}
              >
                <XCircle className="h-4 w-4" aria-hidden="true" />
                <span>Reject Request</span>
              </Button>
            </div>

            {confirmApproveOpen ? (
              <div
                role="dialog"
                aria-modal="true"
                aria-labelledby="confirm-approval-title"
                className="rounded-lg border border-border bg-muted/30 p-4 space-y-3"
              >
                <h3
                  id="confirm-approval-title"
                  className="text-sm font-semibold text-foreground"
                >
                  Confirm Approval
                </h3>
                <p className="text-xs text-muted-foreground">
                  Are you sure you want to approve{" "}
                  <span className="font-medium text-foreground">
                    {approval.action_label}
                  </span>{" "}
                  requested by {approval.agent_name}?
                </p>
                <div className="flex items-center gap-2">
                  <Button
                    type="button"
                    size="sm"
                    disabled={decisionMutation.isPending}
                    onClick={() => void handleConfirmApprove()}
                  >
                    Confirm Approve
                  </Button>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={decisionMutation.isPending}
                    onClick={() => setConfirmApproveOpen(false)}
                  >
                    Cancel
                  </Button>
                </div>
              </div>
            ) : null}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
