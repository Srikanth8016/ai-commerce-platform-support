import * as React from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Flame,
  Hourglass,
  XCircle,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import type {
  ApprovalPriority,
  ApprovalStatus,
} from "@/features/approvals/types/approval.types";

export function ApprovalStatusBadge({
  status,
}: {
  status: ApprovalStatus;
}): React.JSX.Element {
  switch (status) {
    case "approved":
      return (
        <Badge variant="success" className="gap-1">
          <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
          <span>Approved</span>
        </Badge>
      );
    case "rejected":
      return (
        <Badge variant="destructive" className="gap-1">
          <XCircle className="h-3 w-3" aria-hidden="true" />
          <span>Rejected</span>
        </Badge>
      );
    case "expired":
      return (
        <Badge variant="secondary" className="gap-1">
          <Hourglass className="h-3 w-3" aria-hidden="true" />
          <span>Expired</span>
        </Badge>
      );
    case "pending":
    default:
      return (
        <Badge variant="warning" className="gap-1">
          <Clock className="h-3 w-3" aria-hidden="true" />
          <span>Pending Review</span>
        </Badge>
      );
  }
}

export function ApprovalPriorityBadge({
  priority,
}: {
  priority: ApprovalPriority;
}): React.JSX.Element {
  switch (priority) {
    case "urgent":
      return (
        <Badge variant="destructive" className="gap-1">
          <Flame className="h-3 w-3" aria-hidden="true" />
          <span>Urgent</span>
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
