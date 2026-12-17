import * as React from "react";
import { Link } from "react-router-dom";
import { BrainCircuit, Info, Sparkles } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useAiServiceStatus } from "@/features/analytics/hooks/use-analytics";

export function AiInsightsPage(): React.JSX.Element {
  const aiStatusQuery = useAiServiceStatus();

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 border-b border-border pb-6 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
            AI Operational Insights
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            AI-assisted anomaly detection for sales, inventory risks, returns, and support
            trends.
          </p>
        </div>

        <Button asChild variant="outline" size="sm">
          <Link to="/analytics">Back to Analytics</Link>
        </Button>
      </div>

      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-accent" aria-hidden="true" />
              <CardTitle className="text-base">Backend AI Provider Status</CardTitle>
            </div>
            {aiStatusQuery.isLoading ? (
              <Skeleton className="h-5 w-24" />
            ) : aiStatusQuery.isError ? (
              <Badge variant="destructive">Status Unavailable</Badge>
            ) : (
              <Badge variant={aiStatusQuery.data?.configured ? "success" : "secondary"}>
                {aiStatusQuery.data?.configured
                  ? `Connected (${aiStatusQuery.data.provider ?? "groq"})`
                  : "Not Configured"}
              </Badge>
            )}
          </div>
          <CardDescription>GET /api/v1/ai/status</CardDescription>
        </CardHeader>
        <CardContent className="text-sm text-muted-foreground">
          {aiStatusQuery.data?.message ??
            "Checks whether the backend LLM provider is configured."}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <BrainCircuit className="h-4 w-4 text-accent" aria-hidden="true" />
              <CardTitle className="text-base">Automated Business Insights</CardTitle>
            </div>
            <Badge variant="secondary">Endpoint Pending</Badge>
          </div>
          <CardDescription>
            Sales anomalies, inventory shortage predictions, return spikes, and complaint
            patterns
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="flex items-start gap-3 rounded-lg border border-dashed border-border bg-muted/20 p-4 text-sm text-muted-foreground">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
            <div className="space-y-1">
              <p className="font-medium text-foreground">
                Admin AI insights endpoint is not yet implemented on the backend
              </p>
              <p className="text-xs">
                The backend <code className="rounded bg-muted px-1">/api/v1/ai</code>{" "}
                module currently exposes customer shopping &amp; support chat only (
                <code className="rounded bg-muted px-1">/ai/status</code>,{" "}
                <code className="rounded bg-muted px-1">/ai/chat</code>,{" "}
                <code className="rounded bg-muted px-1">/ai/conversations</code>). No
                admin anomaly-detection or insights generation endpoint exists yet, so no
                AI recommendations are fabricated here.
              </p>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
