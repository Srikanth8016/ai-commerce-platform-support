import * as React from "react";
import { CheckCircle2, ShieldAlert, UserCheck } from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useAuth } from "@/features/auth/hooks/use-auth";
import { EscalationStatusBadge } from "@/features/escalations/components/escalation-badges";
import {
  useAssignEscalationMutation,
  useResolveEscalationMutation,
  useSupportAgents,
  useTransitionEscalationMutation,
} from "@/features/escalations/hooks/use-escalations";
import type {
  EscalationDetail,
  EscalationHandoffAction,
} from "@/features/escalations/types/escalation.types";
import { formatDateTime } from "@/lib/utils";

interface EscalationWorkflowPanelProps {
  escalation: EscalationDetail;
}

const TRANSITION_LABELS: Record<EscalationHandoffAction, string> = {
  accept_handoff: "Accept Handoff",
  start_handling: "Start Handling",
  request_info: "Request Additional Info",
  reopen: "Reopen Escalation",
};

export function EscalationWorkflowPanel({
  escalation,
}: EscalationWorkflowPanelProps): React.JSX.Element {
  const { user, hasPermission } = useAuth();
  const agentsQuery = useSupportAgents();
  const assignMutation = useAssignEscalationMutation(escalation.escalation_id);
  const transitionMutation = useTransitionEscalationMutation(
    escalation.escalation_id,
  );
  const resolveMutation = useResolveEscalationMutation(escalation.escalation_id);

  const [selectedAgentId, setSelectedAgentId] = React.useState(
    escalation.assigned_agent_id || "",
  );
  const [confirmReopenOpen, setConfirmReopenOpen] = React.useState(false);
  const [resolutionCategory, setResolutionCategory] = React.useState("");
  const [resolutionSummary, setResolutionSummary] = React.useState("");
  const [resolutionNotes, setResolutionNotes] = React.useState("");
  const [resolutionError, setResolutionError] = React.useState<string | null>(null);

  const canManageEscalation =
    (user?.roles.includes("admin") ?? false) ||
    hasPermission("support:ticket:respond") ||
    hasPermission("admin:dashboard:read");

  const availableAgents =
    agentsQuery.data?.supported === true ? agentsQuery.data.data : [];

  const handleAssign = async (): Promise<void> => {
    if (!selectedAgentId) return;
    try {
      await assignMutation.mutateAsync({ agent_id: selectedAgentId });
    } catch {
      // Handled by mutation onError
    }
  };

  const handleTransition = async (
    action: EscalationHandoffAction,
  ): Promise<void> => {
    if (action === "reopen" && !confirmReopenOpen) {
      setConfirmReopenOpen(true);
      return;
    }
    try {
      await transitionMutation.mutateAsync({ action });
      setConfirmReopenOpen(false);
    } catch {
      // Handled by mutation onError
    }
  };

  const handleResolve = async (): Promise<void> => {
    if (!resolutionCategory.trim() || !resolutionSummary.trim()) {
      setResolutionError(
        "Resolution category and resolution summary are required.",
      );
      return;
    }
    setResolutionError(null);
    try {
      await resolveMutation.mutateAsync({
        resolution_category: resolutionCategory.trim(),
        resolution_summary: resolutionSummary.trim(),
        resolution_notes: resolutionNotes.trim() || undefined,
      });
    } catch {
      // Handled by mutation onError
    }
  };

  return (
    <div className="space-y-6">
      {/* Human Assignment */}
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <UserCheck className="h-4 w-4 text-accent" aria-hidden="true" />
              <CardTitle className="text-base">Human Assignment</CardTitle>
            </div>
            <EscalationStatusBadge status={escalation.status} />
          </div>
          <CardDescription>
            Current owner:{" "}
            <span className="font-medium text-foreground">
              {escalation.assigned_agent_name || "Unassigned"}
            </span>
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {!canManageEscalation ? (
            <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50/40 p-3 text-xs">
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-warning" aria-hidden="true" />
              <span>
                Assignment and handoff controls require{" "}
                <code className="rounded bg-muted px-1">support:ticket:respond</code>{" "}
                or <code className="rounded bg-muted px-1">admin</code> role.
              </span>
            </div>
          ) : (
            <div className="flex flex-wrap items-center gap-2">
              <select
                aria-label="Assign human support agent"
                value={selectedAgentId}
                onChange={(e) => setSelectedAgentId(e.target.value)}
                className="h-10 flex-1 rounded-md border border-input bg-card px-3 text-sm text-foreground"
              >
                <option value="">Select support agent...</option>
                {availableAgents.map((agent) => (
                  <option key={agent.id} value={agent.id}>
                    {agent.name} ({agent.email})
                  </option>
                ))}
              </select>
              <Button
                type="button"
                disabled={!selectedAgentId || assignMutation.isPending}
                onClick={() => void handleAssign()}
              >
                {escalation.assigned_agent_id ? "Reassign Agent" : "Assign Agent"}
              </Button>
            </div>
          )}

          {escalation.assignment_history.length > 0 ? (
            <div className="space-y-1.5 border-t border-border pt-3">
              <p className="text-xs font-medium text-muted-foreground">
                Assignment History
              </p>
              <ul className="space-y-1 text-xs text-muted-foreground">
                {escalation.assignment_history.map((rec) => (
                  <li key={rec.id} className="flex justify-between gap-2">
                    <span>
                      Assigned to{" "}
                      <span className="font-medium text-foreground">
                        {rec.assigned_to_name}
                      </span>
                      {rec.assigned_by_name ? ` by ${rec.assigned_by_name}` : ""}
                    </span>
                    <time dateTime={rec.assigned_at}>
                      {formatDateTime(rec.assigned_at)}
                    </time>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
        </CardContent>
      </Card>

      {/* Handoff Transitions */}
      {canManageEscalation && escalation.allowed_transitions.length > 0 ? (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Handoff Workflow</CardTitle>
            <CardDescription>
              Permitted state transitions returned by the backend.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="flex flex-wrap gap-2">
              {escalation.allowed_transitions.map((action) => (
                <Button
                  key={action}
                  type="button"
                  variant={action === "reopen" ? "outline" : "default"}
                  size="sm"
                  disabled={transitionMutation.isPending}
                  onClick={() => void handleTransition(action)}
                >
                  {TRANSITION_LABELS[action] || action}
                </Button>
              ))}
            </div>

            {confirmReopenOpen ? (
              <div
                role="dialog"
                aria-modal="true"
                aria-labelledby="confirm-reopen-title"
                className="space-y-2 rounded-lg border border-border bg-muted/30 p-3"
              >
                <p id="confirm-reopen-title" className="text-xs font-semibold">
                  Confirm Reopen Escalation
                </p>
                <p className="text-xs text-muted-foreground">
                  Reopening will move this escalation back to active supervisor
                  review.
                </p>
                <div className="flex gap-2">
                  <Button
                    type="button"
                    size="sm"
                    onClick={() => void handleTransition("reopen")}
                  >
                    Confirm Reopen
                  </Button>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() => setConfirmReopenOpen(false)}
                  >
                    Cancel
                  </Button>
                </div>
              </div>
            ) : null}
          </CardContent>
        </Card>
      ) : null}

      {/* Resolution Management */}
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 text-accent" aria-hidden="true" />
            <CardTitle className="text-base">Human Resolution</CardTitle>
          </div>
          <CardDescription>
            Authoritative human resolution record (distinct from AI-generated
            summaries).
          </CardDescription>
        </CardHeader>
        <CardContent>
          {escalation.status === "resolved" ? (
            <dl className="grid gap-3 text-sm sm:grid-cols-2">
              <div>
                <dt className="text-xs font-medium text-muted-foreground">
                  Resolution Category
                </dt>
                <dd className="mt-0.5 text-foreground">
                  {escalation.resolution_category || "—"}
                </dd>
              </div>
              <div>
                <dt className="text-xs font-medium text-muted-foreground">
                  Resolving Agent
                </dt>
                <dd className="mt-0.5 text-foreground">
                  {escalation.resolved_by || "—"}
                </dd>
              </div>
              <div>
                <dt className="text-xs font-medium text-muted-foreground">
                  Resolved Timestamp
                </dt>
                <dd className="mt-0.5 text-foreground">
                  {formatDateTime(escalation.resolved_at)}
                </dd>
              </div>
              <div className="sm:col-span-2">
                <dt className="text-xs font-medium text-muted-foreground">
                  Resolution Summary
                </dt>
                <dd className="mt-0.5 text-foreground">
                  {escalation.resolution_summary || "—"}
                </dd>
              </div>
              {escalation.resolution_notes ? (
                <div className="sm:col-span-2">
                  <dt className="text-xs font-medium text-muted-foreground">
                    Resolution Notes
                  </dt>
                  <dd className="mt-0.5 text-foreground">
                    {escalation.resolution_notes}
                  </dd>
                </div>
              ) : null}
            </dl>
          ) : !canManageEscalation ? (
            <p className="text-xs text-muted-foreground">
              Pending human resolution.
            </p>
          ) : (
            <div className="space-y-3">
              <div className="space-y-1">
                <label
                  htmlFor="resolution-category"
                  className="text-xs font-medium text-foreground"
                >
                  Resolution Category
                </label>
                <Input
                  id="resolution-category"
                  value={resolutionCategory}
                  onChange={(e) => setResolutionCategory(e.target.value)}
                  placeholder="e.g., refund_issued, policy_explained..."
                />
              </div>
              <div className="space-y-1">
                <label
                  htmlFor="resolution-summary"
                  className="text-xs font-medium text-foreground"
                >
                  Resolution Summary
                </label>
                <Input
                  id="resolution-summary"
                  value={resolutionSummary}
                  onChange={(e) => setResolutionSummary(e.target.value)}
                  placeholder="Concise summary of the human resolution..."
                />
              </div>
              <div className="space-y-1">
                <label
                  htmlFor="resolution-notes"
                  className="text-xs font-medium text-foreground"
                >
                  Resolution Notes (Optional)
                </label>
                <textarea
                  id="resolution-notes"
                  rows={2}
                  value={resolutionNotes}
                  onChange={(e) => setResolutionNotes(e.target.value)}
                  placeholder="Internal handoff notes..."
                  className="w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground placeholder:text-muted-foreground"
                />
              </div>
              {resolutionError ? (
                <p role="alert" className="text-xs font-medium text-destructive">
                  {resolutionError}
                </p>
              ) : null}
              <Button
                type="button"
                disabled={resolveMutation.isPending}
                onClick={() => void handleResolve()}
              >
                Record Resolution
              </Button>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
