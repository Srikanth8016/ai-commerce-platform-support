export type ApprovalStatus = "pending" | "approved" | "rejected" | "expired";

export type ApprovalPriority = "low" | "medium" | "high" | "urgent";

export type ApprovalActionType =
  | "refund_request"
  | "order_cancellation"
  | "return_approval"
  | "customer_account_change"
  | "high_value_transaction"
  | "inventory_adjustment"
  | (string & {});

export interface ApprovalRequestSummary {
  approval_id: string;
  action_type: ApprovalActionType;
  action_label: string;
  agent_name: string;
  customer_reference: string | null;
  order_id: string | null;
  order_number: string | null;
  requested_amount: number | null;
  currency: string | null;
  priority: ApprovalPriority;
  status: ApprovalStatus;
  requested_at: string;
  expires_at: string | null;
}

export interface ApprovalRequestDetail extends ApprovalRequestSummary {
  conversation_id: string | null;
  reason: string;
  customer_context: string | null;
  order_summary: Record<string, unknown> | null;
  supporting_evidence: Record<string, unknown> | null;
  policy_notes: string | null;
  target_resource: string | null;
  proposed_changes: Record<string, unknown> | null;
  financial_impact: string | null;
  requested_tool: string | null;
  execution_id: string | null;
  execution_status: string | null;
  reviewer_id: string | null;
  reviewer_name: string | null;
  decision_reason: string | null;
  reviewer_notes: string | null;
  decided_at: string | null;
  version: number;
}

export interface ApprovalOverviewMetrics {
  pending: number;
  approved: number;
  rejected: number;
  expired: number;
  urgent: number;
  average_approval_minutes: number | null;
}

export interface ApprovalListParams {
  page: number;
  page_size: number;
  search?: string;
  status?: ApprovalStatus | "";
  action_type?: string;
  agent_name?: string;
  priority?: ApprovalPriority | "";
  date_from?: string;
  date_to?: string;
  sort_by?: "requested_at" | "expires_at" | "priority";
  sort_dir?: "asc" | "desc";
}

export interface ApprovalListResponse {
  items: ApprovalRequestSummary[];
  total: number;
  page: number;
  page_size: number;
  overview?: ApprovalOverviewMetrics;
}

export interface ApprovalHistoryItem {
  approval_id: string;
  action_type: ApprovalActionType;
  action_label: string;
  agent_name: string;
  reviewer_name: string | null;
  decision: "approved" | "rejected" | "expired";
  decision_reason: string | null;
  decided_at: string;
  execution_id: string | null;
  conversation_id: string | null;
}

export interface ApprovalHistoryParams {
  page: number;
  page_size: number;
  search?: string;
  decision?: "approved" | "rejected" | "expired" | "";
  action_type?: string;
  agent_name?: string;
  date_from?: string;
  date_to?: string;
}

export interface ApprovalHistoryResponse {
  items: ApprovalHistoryItem[];
  total: number;
  page: number;
  page_size: number;
}

export interface ApprovalDecisionPayload {
  decision: "approve" | "reject";
  reason?: string;
  notes?: string;
  expected_version?: number;
}
