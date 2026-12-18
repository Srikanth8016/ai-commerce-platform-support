import * as React from "react";
import { Bot, ShieldCheck } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import type { AiStatusResponse } from "@/features/dashboard/api/console-status-api";
import { formatDateTime } from "@/lib/utils";

interface ProviderInfrastructureCardProps {
  aiData?: AiStatusResponse;
  isLoading: boolean;
  isError: boolean;
  updatedAt: number;
}

export function ProviderInfrastructureCard({
  aiData,
  isLoading,
  isError,
  updatedAt,
}: ProviderInfrastructureCardProps): React.JSX.Element {
  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Bot className="h-4 w-4 text-accent" aria-hidden="true" />
            <CardTitle className="text-base">
              AI Provider &amp; Infrastructure
            </CardTitle>
          </div>
          <Badge variant="secondary" className="gap-1">
            <ShieldCheck className="h-3 w-3 text-emerald-600" aria-hidden="true" />
            <span>Secrets Protected</span>
          </Badge>
        </div>
        <CardDescription>
          Safe provider metadata from <code className="font-mono">/api/v1/ai/status</code>.
          API keys and private credentials are never exposed or editable here.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {isLoading ? (
          <div className="grid gap-3 sm:grid-cols-2">
            <Skeleton className="h-12 w-full" />
            <Skeleton className="h-12 w-full" />
          </div>
        ) : isError ? (
          <p className="text-xs text-destructive">
            Unable to retrieve AI provider status from backend.
          </p>
        ) : (
          <dl className="grid gap-4 text-sm sm:grid-cols-2 lg:grid-cols-3">
            <div>
              <dt className="text-xs font-medium text-muted-foreground">
                Provider Name
              </dt>
              <dd className="mt-0.5 text-foreground">Groq</dd>
            </div>
            <div>
              <dt className="text-xs font-medium text-muted-foreground">
                Model Identifier
              </dt>
              <dd className="mt-0.5 font-mono text-foreground">
                {aiData?.model || "Not configured"}
              </dd>
            </div>
            <div>
              <dt className="text-xs font-medium text-muted-foreground">
                Configuration Status
              </dt>
              <dd className="mt-0.5">
                <Badge variant={aiData?.available ? "warning" : "secondary"}>
                  {aiData?.available
                    ? "Configured (Live probe N/A)"
                    : "Not Configured"}
                </Badge>
              </dd>
            </div>
            <div>
              <dt className="text-xs font-medium text-muted-foreground">
                Last Health-Check Timestamp
              </dt>
              <dd className="mt-0.5 text-foreground">
                {updatedAt ? formatDateTime(updatedAt) : "—"}
              </dd>
            </div>
            <div>
              <dt className="text-xs font-medium text-muted-foreground">
                Request / Error / Latency Telemetry
              </dt>
              <dd className="mt-0.5 text-xs text-muted-foreground">
                Unavailable (no metrics endpoint)
              </dd>
            </div>
            <div>
              <dt className="text-xs font-medium text-muted-foreground">
                Token Usage &amp; Rate Limits
              </dt>
              <dd className="mt-0.5 text-xs text-muted-foreground">
                Unavailable (no telemetry endpoint)
              </dd>
            </div>
          </dl>
        )}
      </CardContent>
    </Card>
  );
}
