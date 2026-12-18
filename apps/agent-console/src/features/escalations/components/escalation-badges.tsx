import * as React from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Flame,
  RotateCcw,
  UserCheck,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import type {
  EscalationPriority,
  EscalationStatus,
} from "@/features/escalations/types/escalation.types";

export function EscalationStatusBadge({
  status,
}: {
  status: EscalationStatus;
}): React.JSX.Element {
  switch (status) {
    case "resolved":
      return (
        <Badge variant="success" className="gap-1">
          <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
          <span>Resolved</span>
        </Badge>
      );
    case "assigned":
      return (
        <Badge variant="default" className="gap-1">
          <UserCheck className="h-3 w-3" aria-hidden="true" />
          <span>Assigned</span>
        </Badge>
      );
    case "in_progress":
      return (
        <Badge variant="default" className="gap-1">
          <Clock className="h-3 w-3" aria-hidden="true" />
          <span>In Progress</span>
        </Badge>
      );
    case "waiting_info":
      return (
        <Badge variant="warning" className="gap-1">
          <Clock className="h-3 w-3" aria-hidden="true" />
          <span>Waiting Info</span>
        </Badge>
      );
    case "reopened":
      return (
        <Badge variant="warning" className="gap-1">
          <RotateCcw className="h-3 w-3" aria-hidden="true" />
          <span>Reopened</span>
        </Badge>
      );
    case "open":
    default:
      return (
        <Badge variant="destructive" className="gap-1">
          <AlertTriangle className="h-3 w-3" aria-hidden="true" />
          <span>Open</span>
        </Badge>
      );
  }
}

export function EscalationPriorityBadge({
  priority,
}: {
  priority: EscalationPriority;
}): React.JSX.Element {
  switch (priority) {
    case "critical":
      return (
        <Badge variant="destructive" className="gap-1">
          <Flame className="h-3 w-3" aria-hidden="true" />
          <span>Critical</span>
        </Badge>
      );
    case "high":
      return (
        <Badge variant="warning" className="gap-1">
          <AlertTriangle className="h-3 w-3" aria-hidden="true" />
          <span>High</span>
        </Badge>
      );
    case "medium":
      return <Badge variant="default">Medium</Badge>;
    case "low":
    default:
      return <Badge variant="secondary">Low</Badge>;
  }
}
