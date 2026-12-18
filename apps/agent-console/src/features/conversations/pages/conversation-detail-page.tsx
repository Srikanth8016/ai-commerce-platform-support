import * as React from "react";
import { Link, useParams } from "react-router-dom";
import {
  AlertCircle,
  ArrowLeft,
  Bot,
  Cpu,
  Info,
  RefreshCw,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { AgentActivityTimeline } from "@/features/conversations/components/agent-activity-timeline";
import { AgentHandoffFlow } from "@/features/conversations/components/agent-handoff-flow";
import { HumanInterventionCard } from "@/features/conversations/components/human-intervention-card";
import { MessageTimeline } from "@/features/conversations/components/message-timeline";
import { useConversationDetail } from "@/features/conversations/hooks/use-conversations";
import { useAiStatus } from "@/features/dashboard/hooks/use-console-status";
import { formatDateTime } from "@/lib/utils";

export function ConversationDetailPage(): React.JSX.Element {
  const { conversationId = "" } = useParams<{ conversationId: string }>();
  const detailQuery = useConversationDetail(conversationId);
  const aiStatus = useAiStatus();

  const detail = detailQuery.data;
  const messages = detail?.messages ?? [];

  const derivedStartTime = React.useMemo(() => {
    if (detail?.started_at) return detail.started_at;
    if (messages.length === 0) return null;
    return messages.reduce(
      (earliest, msg) =>
        new Date(msg.created_at).getTime() < new Date(earliest).getTime()
          ? msg.created_at
          : earliest,
      messages[0].created_at,
    );
  }, [detail?.started_at, messages]);

  const derivedLastActivity = React.useMemo(() => {
    if (detail?.updated_at) return detail.updated_at;
    if (messages.length === 0) return null;
    return messages.reduce(
      (latest, msg) =>
        new Date(msg.created_at).getTime() > new Date(latest).getTime()
          ? msg.created_at
          : latest,
      messages[0].created_at,
    );
  }, [detail?.updated_at, messages]);

  const assignedAgentLabel =
    detail?.assigned_agent ||
    (aiStatus.data?.model
      ? `Customer AI Assistant (${aiStatus.data.model})`
      : "Customer AI Assistant");

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Button asChild variant="ghost" size="sm" className="-ml-2">
          <Link to="/conversations">
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>Back to Conversations</span>
          </Link>
        </Button>

        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={() => void detailQuery.refetch()}
          disabled={detailQuery.isFetching}
        >
          <RefreshCw
            className={detailQuery.isFetching ? "h-4 w-4 animate-spin" : "h-4 w-4"}
            aria-hidden="true"
          />
          <span>Refresh</span>
        </Button>
      </div>

      {/* Conversation Header */}
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <CardTitle className="text-lg">
                {detail?.title || `Conversation ${conversationId}`}
              </CardTitle>
              <CardDescription className="font-mono text-xs">
                ID: {conversationId}
              </CardDescription>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant={detail?.status ? "default" : "secondary"}>
                {detail?.status || "Status Not Provided"}
              </Badge>
              <Badge variant="secondary">
                {detail ? `${messages.length} messages` : "Own-Scope Endpoint"}
              </Badge>
            </div>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          {detailQuery.isLoading ? (
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <Skeleton className="h-12 w-full" />
              <Skeleton className="h-12 w-full" />
              <Skeleton className="h-12 w-full" />
              <Skeleton className="h-12 w-full" />
            </div>
          ) : detailQuery.isError ? (
            <div className="flex flex-col items-start justify-between gap-3 rounded-lg border border-destructive/30 bg-red-50/40 p-4 sm:flex-row sm:items-center">
              <div className="flex items-start gap-2.5 text-sm text-destructive">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                <div>
                  <p className="font-medium">Unable to load conversation details</p>
                  <p className="text-xs text-muted-foreground">
                    <code className="rounded bg-muted px-1">
                      /api/v1/ai/conversations/{conversationId}
                    </code>{" "}
                    only returns sessions owned by the current authenticated user until{" "}
                    <code className="rounded bg-muted px-1">
                      /api/v1/admin/ai/conversations/&#123;conversation_id&#125;
                    </code>{" "}
                    is exposed by the backend.
                  </p>
                </div>
              </div>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => void detailQuery.refetch()}
              >
                Retry
              </Button>
            </div>
          ) : (
            <dl className="grid gap-4 text-sm sm:grid-cols-2 lg:grid-cols-4">
              <div>
                <dt className="text-xs font-medium text-muted-foreground">
                  Customer Reference
                </dt>
                <dd className="mt-0.5 text-foreground">
                  {detail?.customer_reference || "Current Authenticated User"}
                </dd>
              </div>
              <div>
                <dt className="text-xs font-medium text-muted-foreground">
                  Assigned / Active Agent
                </dt>
                <dd className="mt-0.5 flex items-center gap-1.5 text-foreground">
                  <Bot className="h-3.5 w-3.5 text-accent" aria-hidden="true" />
                  <span>{assignedAgentLabel}</span>
                </dd>
              </div>
              <div>
                <dt className="text-xs font-medium text-muted-foreground">
                  Start Time
                </dt>
                <dd className="mt-0.5 text-foreground">
                  {formatDateTime(derivedStartTime)}
                </dd>
              </div>
              <div>
                <dt className="text-xs font-medium text-muted-foreground">
                  Last Activity
                </dt>
                <dd className="mt-0.5 text-foreground">
                  {formatDateTime(derivedLastActivity)}
                </dd>
              </div>
            </dl>
          )}

          {detail?.outcome || detail?.resolution_summary ? (
            <div className="rounded-lg border border-border bg-muted/20 p-3 text-xs">
              <span className="font-medium text-foreground">Outcome: </span>
              <span className="text-muted-foreground">
                {detail.resolution_summary || detail.outcome}
              </span>
            </div>
          ) : null}

          {/* Investigation Actions */}
          <div className="flex flex-wrap items-center gap-2 border-t border-border pt-4">
            <Button asChild variant="outline" size="sm">
              <Link to="/agents">
                <Cpu className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Inspect Agent Registry</span>
              </Link>
            </Button>
            <span className="text-xs text-muted-foreground">
              Related tool executions and cross-customer order links require dedicated
              admin execution endpoints.
            </span>
          </div>
        </CardContent>
      </Card>

      {/* Main Inspection Grid */}
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Message Timeline</CardTitle>
              <CardDescription>
                Chronological transcript distinguishing customers, AI agents, human
                support agents, and system events. Internal prompts and secrets are
                never displayed.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {detailQuery.isLoading ? (
                <div className="space-y-3">
                  <Skeleton className="h-20 w-full" />
                  <Skeleton className="h-20 w-full" />
                </div>
              ) : detailQuery.isError ? (
                <div className="flex items-start gap-2.5 rounded-lg border border-dashed border-border bg-muted/20 p-4 text-xs text-muted-foreground">
                  <Info
                    className="mt-0.5 h-4 w-4 shrink-0 text-accent"
                    aria-hidden="true"
                  />
                  <span>
                    Transcript unavailable because the conversation could not be loaded.
                  </span>
                </div>
              ) : (
                <MessageTimeline
                  messages={messages}
                  defaultAgentName={detail?.assigned_agent || "AI Agent"}
                />
              )}
            </CardContent>
          </Card>
        </div>

        <div className="space-y-6">
          <AgentActivityTimeline events={detail?.events} />
          <AgentHandoffFlow handoffs={detail?.handoffs} />
          <HumanInterventionCard intervention={detail?.human_intervention} />
        </div>
      </div>
    </div>
  );
}
