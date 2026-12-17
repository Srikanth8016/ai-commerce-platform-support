export type ModerationStatus = "pending" | "approved" | "rejected" | "hidden";
export type ReportStatus = "pending" | "reviewed" | "dismissed" | "action_taken";

export interface ReviewModerationHistoryResponse {
  id: string;
  review_id: string;
  previous_status: string | null;
  new_status: string;
  reason: string | null;
  notes: string | null;
  changed_by: string | null;
  created_at: string;
}

export interface AdminReviewResponse {
  id: string;
  product_id: string;
  user_id: string;
  order_item_id: string | null;
  rating: number;
  title: string;
  comment: string;
  is_verified_purchase: boolean;
  helpful_count: number;
  unhelpful_count: number;
  moderation_status: ModerationStatus;
  is_visible: boolean;
  is_deleted: boolean;
  reported_count: number;
  created_at: string;
  updated_at: string;
  moderation_history: ReviewModerationHistoryResponse[];
}

export interface AdminReviewListParams {
  product_id?: string;
  moderation_status?: ModerationStatus;
  include_deleted?: boolean;
  page?: number;
  page_size?: number;
}

export interface AdminReviewListResponse {
  items: AdminReviewResponse[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface ReviewReportResponse {
  id: string;
  review_id: string;
  reported_by: string;
  reason: string;
  description: string | null;
  status: ReportStatus;
  reviewed_by: string | null;
  reviewed_at: string | null;
  resolution_notes: string | null;
  created_at: string;
}

export interface ReviewReportListResponse {
  items: ReviewReportResponse[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface ReviewApprovePayload {
  reason?: string | null;
  notes?: string | null;
}

export interface ReviewModerationReasonPayload {
  reason: string;
  notes?: string | null;
}

export interface ReviewReportResolvePayload {
  status: ReportStatus;
  resolution_notes?: string | null;
}
