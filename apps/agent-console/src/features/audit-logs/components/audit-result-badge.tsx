import * as React from "react";
import {
  AlertTriangle,
  Ban,
  CheckCircle2,
  Clock,
  ShieldAlert,
  XCircle,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import type { AuditResultStatus } from "@/features/audit-logs/types/audit.types";

export function AuditResultBadge({
  result,
}: {
  result: AuditResultStatus;
}): React.JSX.Element {
  switch (result) {
    case "executed":
      return (
        <Badge variant="success" className="gap-1">
          <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
          <span>Executed</span>
        </Badge>
      );
    case "approved":
      return (
        <Badge variant="default" className="gap-1">
          <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
          <span>Approved (Not Executed)</span>
        </Badge>
      );
    case "requested":
      return (
        <Badge variant="warning" className="gap-1">
          <Clock className="h-3 w-3" aria-hidden="true" />
          <span>Requested</span>
        </Badge>
      );
    case "rejected":
      return (
        <Badge variant="secondary" className="gap-1">
          <Ban className="h-3 w-3" aria-hidden="true" />
          <span>Rejected</span>
        </Badge>
      );
    case "denied":
      return (
        <Badge variant="destructive" className="gap-1">
          <ShieldAlert className="h-3 w-3" aria-hidden="true" />
          <span>Denied</span>
        </Badge>
      );
    case "failed":
    default:
      return (
        <Badge variant="destructive" className="gap-1">
          <XCircle className="h-3 w-3" aria-hidden="true" />
          <span>Failed</span>
        </Badge>
      );
  }
}

export function AuditActorBadge({
  actorType,
}: {
  actorType: "agent" | "human" | "system";
}): React.JSX.Element {
  switch (actorType) {
    case "agent":
      return <Badge variant="default">AI Agent</Badge>;
    case "human":
      return <Badge variant="success">Human</Badge>;
    case "system":
    default:
      return (
        <Badge variant="secondary" className="gap-1">
          <AlertTriangle className="h-3 w-3" aria-hidden="true" />
          <span>System</span>
        </Badge>
      );
  }
}
