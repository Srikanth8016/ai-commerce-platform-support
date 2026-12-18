import * as React from "react";
import { Hand, Info } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import type { HumanInterventionRequest } from "@/features/conversations/types/conversation.types";
import { formatDateTime } from "@/lib/utils";

interface HumanInterventionCardProps {
  intervention?: HumanInterventionRequest | null;
}

export function HumanInterventionCard({
  intervention,
}: HumanInterventionCardProps): React.JSX.Element {
  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Hand className="h-4 w-4 text-accent" aria-hidden="true" />
            <CardTitle className="text-base">Human Intervention</CardTitle>
          </div>
          <Badge variant={intervention ? "warning" : "secondary"}>
            {intervention ? intervention.status : "None Requested"}
          </Badge>
        </div>
        <CardDescription>
          Escalation details, assigned human supervisor, and resolution status (read-only).
        </CardDescription>
      </CardHeader>
      <CardContent>
        {!intervention ? (
          <div className="flex items-start gap-2.5 rounded-lg border border-dashed border-border bg-muted/20 p-4 text-sm text-muted-foreground">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
            <p className="text-xs">
              No human intervention or escalation request is attached to this
              conversation. Approval and escalation actions will be available in the
              dedicated Human Approvals workflow.
            </p>
          </div>
        ) : (
          <dl className="grid gap-3 text-sm sm:grid-cols-2">
            <div>
              <dt className="text-xs font-medium text-muted-foreground">
                Escalation Reason
              </dt>
              <dd className="mt-0.5 text-foreground">{intervention.reason}</dd>
            </div>
            <div>
              <dt className="text-xs font-medium text-muted-foreground">
                Requested Team / Role
              </dt>
              <dd className="mt-0.5 text-foreground">
                {intervention.requested_team || "—"}
              </dd>
            </div>
            <div>
              <dt className="text-xs font-medium text-muted-foreground">
                Assigned Human Agent
              </dt>
              <dd className="mt-0.5 text-foreground">
                {intervention.assigned_human_agent || "Unassigned"}
              </dd>
            </div>
            <div>
              <dt className="text-xs font-medium text-muted-foreground">
                Requested At
              </dt>
              <dd className="mt-0.5 text-foreground">
                {formatDateTime(intervention.requested_at)}
              </dd>
            </div>
            {intervention.resolution_details ? (
              <div className="sm:col-span-2">
                <dt className="text-xs font-medium text-muted-foreground">
                  Resolution Details
                </dt>
                <dd className="mt-0.5 text-foreground">
                  {intervention.resolution_details}
                </dd>
              </div>
            ) : null}
          </dl>
        )}
      </CardContent>
    </Card>
  );
}
