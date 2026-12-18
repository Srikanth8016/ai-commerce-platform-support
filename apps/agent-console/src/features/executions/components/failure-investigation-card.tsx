import * as React from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, Cpu, MessageSquare } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { useAuth } from "@/features/auth/hooks/use-auth";
import type { ToolExecutionDetail } from "@/features/executions/types/execution.types";
import { formatDateTime } from "@/lib/utils";

interface FailureInvestigationCardProps {
  execution: ToolExecutionDetail;
}

export function FailureInvestigationCard({
  execution,
}: FailureInvestigationCardProps): React.JSX.Element {
  const { user, hasPermission } = useAuth();
  const canInspectDiagnostics =
    (user?.roles.includes("admin") ?? false) ||
    hasPermission("admin:dashboard:read");

  return (
    <Card className="border-destructive/30">
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-destructive">
            <AlertTriangle className="h-4 w-4" aria-hidden="true" />
            <CardTitle className="text-base">Failure Investigation</CardTitle>
          </div>
          <Badge variant="destructive">
            {execution.error_category || "Execution Error"}
          </Badge>
        </div>
        <CardDescription>
          Diagnostic summary, retry eligibility, and links to the originating context.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <dl className="grid gap-3 text-sm sm:grid-cols-2">
          <div>
            <dt className="text-xs font-medium text-muted-foreground">Tool Name</dt>
            <dd className="mt-0.5 font-mono text-foreground">{execution.tool_name}</dd>
          </div>
          <div>
            <dt className="text-xs font-medium text-muted-foreground">Agent</dt>
            <dd className="mt-0.5 text-foreground">{execution.agent_name}</dd>
          </div>
          <div>
            <dt className="text-xs font-medium text-muted-foreground">
              Execution Timestamp
            </dt>
            <dd className="mt-0.5 text-foreground">
              {formatDateTime(execution.started_at)}
            </dd>
          </div>
          <div>
            <dt className="text-xs font-medium text-muted-foreground">
              Retry Information
            </dt>
            <dd className="mt-0.5 text-foreground">
              Attempts: {execution.retry_count} •{" "}
              {execution.retry_eligible ? "Retry eligible" : "Not retry eligible"}
            </dd>
          </div>
          <div className="sm:col-span-2">
            <dt className="text-xs font-medium text-muted-foreground">
              Error Message
            </dt>
            <dd className="mt-1 rounded-md border border-destructive/20 bg-red-50/50 p-2.5 text-xs text-destructive">
              {execution.error_message || "No error message provided by backend."}
            </dd>
          </div>
        </dl>

        {execution.stack_trace ? (
          canInspectDiagnostics ? (
            <div className="space-y-1">
              <p className="text-xs font-medium text-muted-foreground">
                Diagnostic Trace (Admin Restricted)
              </p>
              <pre className="max-h-40 overflow-auto rounded-md border border-border bg-muted/40 p-2.5 font-mono text-[11px] text-foreground">
                {execution.stack_trace}
              </pre>
            </div>
          ) : (
            <p className="text-xs text-muted-foreground">
              Internal stack traces are restricted to users with{" "}
              <code className="rounded bg-muted px-1">admin:dashboard:read</code>{" "}
              permission.
            </p>
          )
        ) : null}

        <div className="flex flex-wrap items-center gap-2 border-t border-border pt-3">
          {execution.conversation_id ? (
            <Button asChild variant="outline" size="sm">
              <Link to={`/conversations/${execution.conversation_id}`}>
                <MessageSquare className="h-3.5 w-3.5" aria-hidden="true" />
                <span>View Related Conversation</span>
              </Link>
            </Button>
          ) : null}
          <Button asChild variant="outline" size="sm">
            <Link to="/agents">
              <Cpu className="h-3.5 w-3.5" aria-hidden="true" />
              <span>View Agent Registry</span>
            </Link>
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
