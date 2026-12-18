import * as React from "react";
import {
  Bot,
  Headset,
  Info,
  Search,
  Terminal,
  User,
  X,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import type {
  AiMessageResponse,
  ConversationSpeakerRole,
} from "@/features/conversations/types/conversation.types";
import { cn, formatDateTime } from "@/lib/utils";

interface MessageTimelineProps {
  messages: AiMessageResponse[];
  defaultAgentName?: string | null;
}

function resolveSpeakerRole(message: AiMessageResponse): ConversationSpeakerRole {
  if (message.speaker_role) return message.speaker_role;
  return message.role === "user" ? "user" : "assistant";
}

function getSpeakerMeta(
  role: ConversationSpeakerRole,
  agentName?: string | null,
): {
  label: string;
  badgeVariant: "default" | "secondary" | "success" | "warning";
  icon: React.ComponentType<{ className?: string }>;
  containerClass: string;
} {
  switch (role) {
    case "user":
      return {
        label: "Customer",
        badgeVariant: "default",
        icon: User,
        containerClass: "border-border bg-card",
      };
    case "human_agent":
      return {
        label: agentName || "Human Support Agent",
        badgeVariant: "warning",
        icon: Headset,
        containerClass: "border-amber-200 bg-amber-50/40",
      };
    case "system":
      return {
        label: "System Event",
        badgeVariant: "secondary",
        icon: Terminal,
        containerClass: "border-dashed border-border bg-muted/30",
      };
    case "assistant":
    default:
      return {
        label: agentName || "AI Agent",
        badgeVariant: "success",
        icon: Bot,
        containerClass: "border-emerald-200/70 bg-emerald-50/20",
      };
  }
}

export function MessageTimeline({
  messages,
  defaultAgentName,
}: MessageTimelineProps): React.JSX.Element {
  const [query, setQuery] = React.useState("");
  const [speakerFilter, setSpeakerFilter] = React.useState<
    "all" | ConversationSpeakerRole
  >("all");

  const sortedMessages = React.useMemo(() => {
    return [...messages].sort(
      (a, b) => new Date(a.created_at).getTime() - new Date(b.created_at).getTime(),
    );
  }, [messages]);

  const filteredMessages = React.useMemo(() => {
    const term = query.trim().toLowerCase();
    return sortedMessages.filter((msg) => {
      const role = resolveSpeakerRole(msg);
      if (speakerFilter !== "all" && role !== speakerFilter) {
        return false;
      }
      if (!term) return true;
      return (
        msg.content.toLowerCase().includes(term) ||
        (msg.agent_name?.toLowerCase().includes(term) ?? false)
      );
    });
  }, [sortedMessages, query, speakerFilter]);

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="relative flex-1">
          <Search
            className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-muted-foreground"
            aria-hidden="true"
          />
          <Input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search messages in this conversation..."
            aria-label="Search conversation messages"
            className="pl-9 pr-9"
          />
          {query ? (
            <button
              type="button"
              onClick={() => setQuery("")}
              aria-label="Clear message search"
              className="absolute top-1/2 right-2.5 -translate-y-1/2 text-muted-foreground hover:text-foreground"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          ) : null}
        </div>

        <select
          aria-label="Filter messages by speaker"
          value={speakerFilter}
          onChange={(e) =>
            setSpeakerFilter(e.target.value as "all" | ConversationSpeakerRole)
          }
          className="h-10 rounded-md border border-input bg-card px-3 text-sm text-foreground"
        >
          <option value="all">All speakers ({sortedMessages.length})</option>
          <option value="user">Customer</option>
          <option value="assistant">AI Agent</option>
          <option value="human_agent">Human Support Agent</option>
          <option value="system">System Events</option>
        </select>
      </div>

      {filteredMessages.length === 0 ? (
        <div className="flex items-start gap-2.5 rounded-lg border border-dashed border-border bg-muted/20 p-4 text-sm text-muted-foreground">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
          <span>
            {sortedMessages.length === 0
              ? "No messages recorded in this conversation."
              : "No messages match the current search or speaker filter."}
          </span>
        </div>
      ) : (
        <ol
          aria-label="Conversation message timeline"
          className="space-y-3"
        >
          {filteredMessages.map((msg) => {
            const role = resolveSpeakerRole(msg);
            const meta = getSpeakerMeta(role, msg.agent_name ?? defaultAgentName);
            const Icon = meta.icon;

            return (
              <li
                key={msg.id}
                className={cn(
                  "rounded-lg border p-4 transition-colors",
                  meta.containerClass,
                )}
              >
                <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <Icon className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
                    <Badge variant={meta.badgeVariant}>{meta.label}</Badge>
                    {msg.message_type ? (
                      <Badge variant="secondary" className="text-[10px]">
                        {msg.message_type}
                      </Badge>
                    ) : null}
                  </div>
                  <time
                    dateTime={msg.created_at}
                    className="text-xs text-muted-foreground"
                  >
                    {formatDateTime(msg.created_at)}
                  </time>
                </div>
                <p className="whitespace-pre-wrap break-words text-sm text-foreground">
                  {msg.content}
                </p>
              </li>
            );
          })}
        </ol>
      )}
    </div>
  );
}
