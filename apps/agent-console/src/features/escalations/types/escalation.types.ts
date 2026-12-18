export type EscalationStatus =
  | "open"
  | "assigned"
  | "in_progress"
  | "waiting_info"
  | "resolved"
  | "reopened";

export type EscalationPriority = "low" | "medium" | "high" | "critical";

export type EscalationSupervisorView =
  | "all"
  | "unassigned"
  | "high_priority"
  | "waiting_action"
  | "recently_resolved";

export type EscalationTimelineEventType =
  | "escalation_created"
  | "supervisor_notified"
  | "human_agent_assigned"
  | "human_agent_accepted"
  | "status_changed"
  | "customer_contacted"
  | "resolution_recorded";

export type EscalationHandoffAction =
  | "accept_handoff"
  | "start_handling"
  | "request_info"
  | "reopen";

export interface EscalationSummary {
  escalation_id: string;
  conversation_id: string | null;
  customer_reference: string | null;
  triggering_agent: string;
  reason: string;
  priority: EscalationPriority;
  status: EscalationStatus;
  assigned_agent_id: string | null;
  assigned_agent_name: string | null;
  created_at: string;
  updated_at: string;
  sla_breach_at?: string | null;
}

export interface EscalationTimelineEvent {
  id: string;
  event_type: EscalationTimelineEventType;
  timestamp: string;
  actor_name: string | null;
  details: string | null;
}

export interface EscalationAssignmentRecord {
  id: string;
  assigned_to_id: string;
  assigned_to_name: string;
  assigned_by_name: string | null;
  assigned_at: string;
}

export interface EscalationRelevantMessage {
  id: string;
  speaker: string;
  content: string;
  created_at: string;
}

export interface EscalationDetail extends EscalationSummary {
  order_id: string | null;
  order_number: string | null;
  customer_issue: string | null;
  ai_summary: string | null;
  relevant_messages: EscalationRelevantMessage[];
  execution_ids: string[];
  approval_ids: string[];
  support_ticket_id: string | null;
  timeline: EscalationTimelineEvent[];
  assignment_history: EscalationAssignmentRecord[];
  allowed_transitions: EscalationHandoffAction[];
  resolution_category: string | null;
  resolution_summary: string | null;
  resolution_notes: string | null;
  resolved_at: string | null;
  resolved_by: string | null;
}

export interface SupportAgentOption {
  id: string;
  name: string;
  email: string;
  active_escalations_count?: number;
}

export interface EscalationOverviewMetrics {
  total: number;
  open: number;
  assigned: number;
  unassigned: number;
  in_progress: number;
  resolved: number;
  critical: number;
  average_resolution_minutes: number | null;
  agent_workload?: SupportAgentOption[];
}

export interface EscalationListParams {
  page: number;
  page_size: number;
  view?: EscalationSupervisorView;
  search?: string;
  status?: EscalationStatus | "";
  priority?: EscalationPriority | "";
  reason?: string;
  triggering_agent?: string;
  assigned_agent_id?: string;
  date_from?: string;
  date_to?: string;
  sort_by?: "created_at" | "updated_at" | "priority";
  sort_dir?: "asc" | "desc";
}

export interface EscalationListResponse {
  items: EscalationSummary[];
  total: number;
  page: number;
  page_size: number;
  overview?: EscalationOverviewMetrics;
}

export interface AssignEscalationPayload {
  agent_id: string;
}

export interface TransitionEscalationPayload {
  action: EscalationHandoffAction;
  note?: string;
}

export interface ResolveEscalationPayload {
  resolution_category: string;
  resolution_summary: string;
  resolution_notes?: string;
}
