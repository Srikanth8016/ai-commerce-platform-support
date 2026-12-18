export type ToolExecutionStatus =
  | "pending_approval"
  | "running"
  | "succeeded"
  | "failed"
  | "cancelled";

export type ToolExecutionTraceEventType =
  | "agent_started"
  | "tool_selected"
  | "tool_invocation_requested"
  | "authorization_checked"
  | "approval_requested"
  | "tool_execution_started"
  | "tool_execution_completed"
  | "tool_execution_failed"
  | "agent_resumed"
  | "agent_completed";

export interface ToolExecutionSummary {
  execution_id: string;
  tool_name: string;
  agent_name: string;
  conversation_id: string | null;
  status: ToolExecutionStatus;
  started_at: string;
  completed_at: string | null;
  duration_ms: number | null;
  initiated_by: string | null;
  error_category?: string | null;
  error_message?: string | null;
}

export interface ToolExecutionTraceEvent {
  id: string;
  event_type: ToolExecutionTraceEventType;
  timestamp: string;
  agent_name: string | null;
  tool_name: string | null;
  duration_ms: number | null;
  status: string;
  error_details: string | null;
}

export interface ToolRegistryMetadata {
  tool_name: string;
  description: string;
  input_schema: Record<string, unknown> | null;
  required_permissions: string[];
  classification: "read" | "write";
  associated_agents: string[];
}

export interface ToolExecutionDetail extends ToolExecutionSummary {
  input_payload: unknown;
  output_payload: unknown;
  execution_metadata: Record<string, unknown> | null;
  retry_count: number;
  retry_eligible: boolean;
  stack_trace?: string | null;
  trace_events: ToolExecutionTraceEvent[];
  tool_definition: ToolRegistryMetadata | null;
}

export interface ToolFrequencyMetric {
  tool_name: string;
  count: number;
}

export interface ToolExecutionOverviewMetrics {
  total: number;
  succeeded: number;
  failed: number;
  running: number;
  pending_approval: number;
  average_duration_ms: number | null;
  top_tools: ToolFrequencyMetric[];
}

export interface ToolExecutionListParams {
  page: number;
  page_size: number;
  search?: string;
  tool_name?: string;
  agent_name?: string;
  status?: ToolExecutionStatus | "";
  conversation_id?: string;
  failure_only?: boolean;
  date_from?: string;
  date_to?: string;
  sort_by?: "started_at" | "duration_ms" | "tool_name";
  sort_dir?: "asc" | "desc";
}

export interface ToolExecutionListResponse {
  items: ToolExecutionSummary[];
  total: number;
  page: number;
  page_size: number;
  overview?: ToolExecutionOverviewMetrics;
}
