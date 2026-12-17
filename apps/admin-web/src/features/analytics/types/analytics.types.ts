export interface ShipmentStatusCount {
  status: string;
  count: number;
}

export interface ShipmentSummaryResponse {
  total_shipments: number;
  by_status: ShipmentStatusCount[];
}

export interface AdminReviewSummaryResponse {
  total_reviews: number;
  pending_reviews: number;
  approved_reviews: number;
  rejected_reviews: number;
  hidden_reviews: number;
  pending_reports: number;
  average_rating: string | number;
}

export interface ReturnCountSummary {
  total: number;
}

export interface AiServiceStatusResponse {
  configured: boolean;
  provider: string | null;
  model: string | null;
  message: string;
}
