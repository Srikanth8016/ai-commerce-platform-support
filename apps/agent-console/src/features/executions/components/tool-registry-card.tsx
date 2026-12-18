import * as React from "react";
import { Info, Shield, Wrench } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { JsonPayloadViewer } from "@/features/executions/components/json-payload-viewer";
import type { ToolRegistryMetadata } from "@/features/executions/types/execution.types";

interface ToolRegistryCardProps {
  toolName: string;
  toolDefinition: ToolRegistryMetadata | null;
}

export function ToolRegistryCard({
  toolName,
  toolDefinition,
}: ToolRegistryCardProps): React.JSX.Element {
  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Wrench className="h-4 w-4 text-accent" aria-hidden="true" />
            <CardTitle className="text-base">Tool Registry Metadata</CardTitle>
          </div>
          {toolDefinition ? (
            <Badge
              variant={
                toolDefinition.classification === "write" ? "warning" : "success"
              }
            >
              {toolDefinition.classification === "write" ? "Write Tool" : "Read-Only"}
            </Badge>
          ) : (
            <Badge variant="secondary">Registry Pending</Badge>
          )}
        </div>
        <CardDescription>
          Read-only specification for <code className="font-mono">{toolName}</code>.
          Direct tool execution is disabled from monitoring views.
        </CardDescription>
      </CardHeader>
      <CardContent>
        {!toolDefinition ? (
          <div className="flex items-start gap-2.5 rounded-lg border border-dashed border-border bg-muted/20 p-4 text-xs text-muted-foreground">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
            <span>
              Tool registry metadata is not yet exposed by{" "}
              <code className="rounded bg-muted px-1">/api/v1/admin/ai/tools</code>.
            </span>
          </div>
        ) : (
          <div className="space-y-4">
            <p className="text-sm text-foreground">{toolDefinition.description}</p>

            <div className="grid gap-3 text-xs sm:grid-cols-2">
              <div>
                <p className="mb-1 flex items-center gap-1 font-medium text-muted-foreground">
                  <Shield className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Required Permissions</span>
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {toolDefinition.required_permissions.length > 0 ? (
                    toolDefinition.required_permissions.map((perm) => (
                      <Badge key={perm} variant="secondary" className="font-mono">
                        {perm}
                      </Badge>
                    ))
                  ) : (
                    <span className="text-muted-foreground">None listed</span>
                  )}
                </div>
              </div>

              <div>
                <p className="mb-1 font-medium text-muted-foreground">
                  Associated Agents
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {toolDefinition.associated_agents.length > 0 ? (
                    toolDefinition.associated_agents.map((agent) => (
                      <Badge key={agent} variant="secondary">
                        {agent}
                      </Badge>
                    ))
                  ) : (
                    <span className="text-muted-foreground">None listed</span>
                  )}
                </div>
              </div>
            </div>

            {toolDefinition.input_schema ? (
              <JsonPayloadViewer
                title="Input Schema"
                payload={toolDefinition.input_schema}
              />
            ) : null}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
