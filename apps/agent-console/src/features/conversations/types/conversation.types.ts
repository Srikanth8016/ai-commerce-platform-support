/**
 * Types matching the backend AI conversation schemas in
 * `backend/app/modules/ai/schemas.py`, plus strictly-typed optional contracts
 * for future orchestration, handoff, and human-intervention telemetry.
 */

export type ConversationSpeakerRole =
  | "user"
  | "assistant"
  | "human_agent"
  | "system";

export interface AiMessageResponse {
  id: string;
  role: "user" | "assistant";
  content: string;
  created_at: string;
  speaker_role?: ConversationSpeakerRole;
  agent_name?: string | null;
  message_type?: string | null;
}

export interface AiConversationSummary {
  conversation_id: string;
  title: string;
  updated_at: string;
  message_count: number;
  /** Optional fields reserved for future admin conversation endpoints */
  customer_reference?: string | null;
  current_agent?: string | null;
  status?: ConversationLifecycleStatus | null;
  started_at?: string | null;
  outcome?: string | null;
  is_escalated?: boolean;
}

export interface AiConversationDetail {
  conversation_id: string;
  title: string;
  messages: AiMessageResponse[];
  /** Optional fields reserved for future admin conversation endpoints */
  customer_reference?: string | null;
  status?: ConversationLifecycleStatus | null;
  started_at?: string | null;
  updated_at?: string | null;
  assigned_agent?: string | null;
  outcome?: string | null;
  resolution_summary?: string | null;
  events?: OrchestrationEvent[];
  handoffs?: AgentHandoffRecord[];
  human_intervention?: HumanInterventionRequest | null;
}

export type ConversationLifecycleStatus =
  | "active"
  | "completed"
  | "failed"
  | "escalated"
  | "awaiting_human";

export type OrchestrationEventType =
  | "agent_started"
  | "agent_completed"
  | "agent_handoff"
  | "tool_requested"
  | "tool_completed"
  | "human_intervention_requested"
  | "conversation_escalated"
  | "conversation_resolved";

export interface OrchestrationEvent {
  id: string;
  event_type: OrchestrationEventType;
  agent_name: string | null;
  timestamp: string;
  summary: string;
  tool_name?: string | null;
  execution_id?: string | null;
}

export interface AgentHandoffRecord {
  id: string;
  previous_agent: string;
  next_agent: string;
  reason: string | null;
  timestamp: string;
  result: string | null;
}

export interface HumanInterventionRequest {
  id: string;
  reason: string;
  requested_team: string | null;
  status: string;
  assigned_human_agent: string | null;
  resolution_details: string | null;
  requested_at: string | null;
}

export type ConversationSortField = "updated_at" | "message_count" | "title";
export type SortDirection = "asc" | "desc";
