export type AuditActorType = "agent" | "human" | "system";

export type AuditResultStatus =
  | "requested"
  | "approved"
  | "executed"
  | "failed"
  | "rejected"
  | "denied";

export type AuditGovernanceView =
  | "all"
  | "agent_actions"
  | "approval_required"
  | "denied"
  | "failed_tools"
  | "approval_decisions"
  | "human_overrides"
  | "escalations";

export interface AuditLogEntry {
  event_id: string;
  event_type: string;
  actor_type: AuditActorType;
  actor_id: string;
  agent_name: string | null;
  action: string;
  target_resource: string | null;
  result: AuditResultStatus;
  timestamp: string;
  correlation_id: string | null;
  conversation_id: string | null;
  execution_id: string | null;
  approval_id: string | null;
  escalation_id: string | null;
  support_ticket_id?: string | null;
}

export interface AuditEventDetail extends AuditLogEntry {
  metadata: Record<string, unknown> | null;
  retention_policy?: string | null;
}

export interface AuditOverviewMetrics {
  total: number;
  agent_initiated: number;
  human_initiated: number;
  tool_executions: number;
  approval_decisions: number;
  escalations: number;
  failed_or_denied: number;
  security_events: number;
}

export interface AuditListParams {
  page: number;
  page_size: number;
  governance_view?: AuditGovernanceView;
  search?: string;
  event_type?: string;
  actor_type?: AuditActorType | "";
  agent_name?: string;
  action?: string;
  result?: AuditResultStatus | "";
  correlation_id?: string;
  date_from?: string;
  date_to?: string;
  sort_by?: "timestamp" | "event_type" | "result";
  sort_dir?: "asc" | "desc";
}

export interface AuditListResponse {
  items: AuditLogEntry[];
  total: number;
  page: number;
  page_size: number;
  overview?: AuditOverviewMetrics;
}
