import * as React from "react";
import { Link, useParams } from "react-router-dom";
import { AlertCircle, ArrowLeft, Cpu, Info } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { PLANNED_AGENTS } from "@/features/agents/data/planned-agents";
import { useAiStatus } from "@/features/dashboard/hooks/use-console-status";
import { cn } from "@/lib/utils";

type DetailTab = "overview" | "capabilities" | "tools" | "executions" | "configuration";

const TABS: Array<{ id: DetailTab; label: string }> = [
  { id: "overview", label: "Overview" },
  { id: "capabilities", label: "Capabilities" },
  { id: "tools", label: "Tools" },
  { id: "executions", label: "Execution History" },
  { id: "configuration", label: "Configuration" },
];

export function AgentDetailPage(): React.JSX.Element {
  const { agentId = "" } = useParams<{ agentId: string }>();
  const [activeTab, setActiveTab] = React.useState<DetailTab>("overview");
  const aiStatus = useAiStatus();

  const agent = PLANNED_AGENTS.find((item) => item.id === agentId);

  return (
    <div className="space-y-6">
      <div>
        <Button asChild variant="ghost" size="sm" className="-ml-2 mb-2">
          <Link to="/agents">
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>Back to Agent Registry</span>
          </Link>
        </Button>
      </div>

      {!agent ? (
        <div className="flex items-center gap-2 rounded-xl border border-destructive/30 bg-red-50/60 p-4 text-sm text-destructive">
          <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>Agent specification not found.</span>
        </div>
      ) : (
        <>
          <div className="flex flex-col gap-3 border-b border-border pb-6 sm:flex-row sm:items-center sm:justify-between">
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <Cpu className="h-5 w-5 text-accent" aria-hidden="true" />
                <h1 className="text-2xl font-bold tracking-tight text-foreground">
                  {agent.name}
                </h1>
                <Badge variant="secondary">Planned</Badge>
              </div>
              <p className="text-sm text-muted-foreground">{agent.agentType}</p>
            </div>
          </div>

          {/* Detail Tabs */}
          <div
            role="tablist"
            aria-label="Agent detail sections"
            className="flex flex-wrap gap-2 border-b border-border pb-3"
          >
            {TABS.map((tab) => (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={activeTab === tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={cn(
                  "rounded-lg px-3 py-1.5 text-sm font-medium transition-colors cursor-pointer",
                  activeTab === tab.id
                    ? "bg-primary text-primary-foreground"
                    : "text-muted-foreground hover:bg-muted hover:text-foreground",
                )}
              >
                {tab.label}
              </button>
            ))}
          </div>

          {activeTab === "overview" ? (
            <Card role="tabpanel" aria-label="Overview">
              <CardHeader>
                <CardTitle className="text-base">Agent Overview</CardTitle>
                <CardDescription>Safe non-secret architecture metadata</CardDescription>
              </CardHeader>
              <CardContent className="space-y-3 text-sm">
                <p className="text-foreground">{agent.description}</p>
                <div className="grid gap-2 border-t border-border pt-3 text-xs sm:grid-cols-2">
                  <div>
                    <span className="text-muted-foreground">Identifier: </span>
                    <span className="font-mono text-foreground">{agent.id}</span>
                  </div>
                  <div>
                    <span className="text-muted-foreground">Status: </span>
                    <span className="font-medium text-foreground">Planned</span>
                  </div>
                </div>
              </CardContent>
            </Card>
          ) : null}

          {activeTab === "capabilities" ? (
            <Card role="tabpanel" aria-label="Capabilities">
              <CardHeader>
                <CardTitle className="text-base">Planned Capabilities</CardTitle>
                <CardDescription>Intended customer and operational workflows</CardDescription>
              </CardHeader>
              <CardContent className="flex flex-wrap gap-2">
                {agent.plannedCapabilities.map((cap) => (
                  <Badge key={cap} variant="secondary">
                    {cap}
                  </Badge>
                ))}
              </CardContent>
            </Card>
          ) : null}

          {activeTab === "tools" ? (
            <Card role="tabpanel" aria-label="Tools">
              <CardHeader>
                <CardTitle className="text-base">Registered Tools</CardTitle>
                <CardDescription>Backend tool registry bindings</CardDescription>
              </CardHeader>
              <CardContent>
                <div className="flex items-start gap-2.5 rounded-lg border border-dashed border-border bg-muted/20 p-4 text-xs text-muted-foreground">
                  <Info className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
                  <span>
                    Tool registry endpoint (
                    <code className="rounded bg-muted px-1">/api/v1/admin/ai/tools</code>)
                    is not yet implemented on the backend.
                  </span>
                </div>
              </CardContent>
            </Card>
          ) : null}

          {activeTab === "executions" ? (
            <Card role="tabpanel" aria-label="Execution History">
              <CardHeader>
                <CardTitle className="text-base">Execution History</CardTitle>
                <CardDescription>Recent agent runs and error summaries</CardDescription>
              </CardHeader>
              <CardContent>
                <div className="flex items-start gap-2.5 rounded-lg border border-dashed border-border bg-muted/20 p-4 text-xs text-muted-foreground">
                  <Info className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
                  <span>
                    Execution telemetry endpoint (
                    <code className="rounded bg-muted px-1">
                      /api/v1/admin/ai/executions
                    </code>
                    ) is not yet implemented on the backend.
                  </span>
                </div>
              </CardContent>
            </Card>
          ) : null}

          {activeTab === "configuration" ? (
            <Card role="tabpanel" aria-label="Configuration">
              <CardHeader>
                <CardTitle className="text-base">Runtime Configuration</CardTitle>
                <CardDescription>
                  Read-only safe metadata (secrets and system prompts are never exposed)
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="flex items-center justify-between rounded-lg border border-border p-3 text-sm">
                  <span className="text-muted-foreground">Backend Active Model</span>
                  <span className="font-mono text-xs text-foreground">
                    {aiStatus.data?.model ?? "Not reported"}
                  </span>
                </div>

                <div className="flex items-start gap-2.5 rounded-lg border border-dashed border-border bg-muted/20 p-4 text-xs text-muted-foreground">
                  <Info className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
                  <span>
                    Editable agent configuration and enable/disable controls are not yet
                    supported by the backend API, so no configuration mutation form is
                    rendered.
                  </span>
                </div>
              </CardContent>
            </Card>
          ) : null}
        </>
      )}
    </div>
  );
}
