import type { PublicReview } from "@/features/products/types/product.types";

export type ModerationStatus = "pending" | "approved" | "rejected" | "hidden";
export type VoteType = "helpful" | "unhelpful";
export type ReportReason =
  | "spam"
  | "abusive_content"
  | "fake_review"
  | "irrelevant"
  | "inappropriate_image"
  | "other";

export interface ReviewCreateRequest {
  rating: number;
  title: string;
  comment: string;
  order_item_id?: string | null;
}

export interface CustomerReviewResponse extends PublicReview {
  user_id: string;
  order_item_id: string | null;
  moderation_status: ModerationStatus;
  is_visible: boolean;
}

export interface ReviewVoteRequest {
  vote_type: VoteType;
}

export interface ReviewReportCreateRequest {
  reason: ReportReason;
  description?: string | null;
}

export interface ReviewReportResponse {
  id: string;
  review_id: string;
  reported_by: string;
  reason: ReportReason;
  description: string | null;
  status: string;
  created_at: string;
}
