import * as React from "react";
import { CheckCircle2, Flag, Star, ThumbsDown, ThumbsUp } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import { useAuth } from "@/features/auth/hooks/use-auth";
import type { PublicReview } from "@/features/products/types/product.types";
import {
  useReportReview,
  useVoteReview,
} from "@/features/reviews/hooks/use-submit-review";
import type { ReportReason } from "@/features/reviews/types/review.types";
import { cn, formatDate } from "@/lib/utils";

const REPORT_REASONS: Array<{ value: ReportReason; label: string }> = [
  { value: "spam", label: "Spam or advertising" },
  { value: "abusive_content", label: "Abusive or offensive content" },
  { value: "fake_review", label: "Suspected fake review" },
  { value: "irrelevant", label: "Not relevant to this product" },
  { value: "inappropriate_image", label: "Inappropriate image" },
  { value: "other", label: "Other" },
];

interface ReviewCardProps {
  review: PublicReview;
  productId: string;
}

export function ReviewCard({
  review,
  productId,
}: ReviewCardProps): React.JSX.Element {
  const { isAuthenticated } = useAuth();
  const voteReview = useVoteReview(productId);
  const reportReview = useReportReview();
  const [reportOpen, setReportOpen] = React.useState(false);
  const [reportReason, setReportReason] = React.useState<ReportReason>("spam");
  const [reportDescription, setReportDescription] = React.useState("");

  const handleReportSubmit = (): void => {
    reportReview.mutate(
      {
        reviewId: review.id,
        payload: {
          reason: reportReason,
          description: reportDescription.trim() || null,
        },
      },
      {
        onSuccess: () => {
          setReportOpen(false);
          setReportDescription("");
        },
      },
    );
  };

  return (
    <Card>
      <CardContent className="space-y-3 p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <div
              className="flex items-center gap-0.5"
              aria-label={`${review.rating} out of 5 stars`}
            >
              {Array.from({ length: 5 }).map((_, idx) => (
                <Star
                  key={idx}
                  className={cn(
                    "h-4 w-4",
                    idx < review.rating
                      ? "fill-amber-400 text-amber-400"
                      : "text-muted",
                  )}
                  aria-hidden="true"
                />
              ))}
            </div>
            {review.is_verified_purchase ? (
              <Badge variant="success" className="gap-1">
                <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                Verified Purchase
              </Badge>
            ) : null}
          </div>
          <span className="text-xs text-muted-foreground">
            {formatDate(review.created_at)}
          </span>
        </div>

        <h3 className="text-sm font-semibold text-foreground">{review.title}</h3>
        <p className="text-sm text-muted-foreground">{review.comment}</p>

        {isAuthenticated ? (
          <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border pt-3">
            <div className="flex items-center gap-2">
              <Button
                type="button"
                variant="ghost"
                size="sm"
                disabled={voteReview.isPending}
                onClick={() =>
                  voteReview.mutate({ reviewId: review.id, voteType: "helpful" })
                }
                aria-label={`Mark review helpful (${review.helpful_count})`}
                className="h-7 px-2 text-xs text-muted-foreground hover:text-foreground"
              >
                <ThumbsUp className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Helpful ({review.helpful_count})</span>
              </Button>

              <Button
                type="button"
                variant="ghost"
                size="sm"
                disabled={voteReview.isPending}
                onClick={() =>
                  voteReview.mutate({ reviewId: review.id, voteType: "unhelpful" })
                }
                aria-label={`Mark review unhelpful (${review.unhelpful_count})`}
                className="h-7 px-2 text-xs text-muted-foreground hover:text-foreground"
              >
                <ThumbsDown className="h-3.5 w-3.5" aria-hidden="true" />
                <span>({review.unhelpful_count})</span>
              </Button>
            </div>

            <Dialog open={reportOpen} onOpenChange={setReportOpen}>
              <DialogTrigger asChild>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  aria-label="Report review"
                  className="h-7 px-2 text-xs text-muted-foreground hover:text-destructive"
                >
                  <Flag className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Report</span>
                </Button>
              </DialogTrigger>
              <DialogContent>
                <div className="space-y-4">
                  <div className="space-y-1">
                    <DialogTitle>Report Review</DialogTitle>
                    <DialogDescription>
                      Flag this review for moderator investigation.
                    </DialogDescription>
                  </div>

                  <div className="space-y-1.5">
                    <Label htmlFor={`report-reason-${review.id}`}>Reason</Label>
                    <select
                      id={`report-reason-${review.id}`}
                      value={reportReason}
                      onChange={(e) => setReportReason(e.target.value as ReportReason)}
                      className="flex h-10 w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground"
                    >
                      {REPORT_REASONS.map((r) => (
                        <option key={r.value} value={r.value}>
                          {r.label}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div className="space-y-1.5">
                    <Label htmlFor={`report-desc-${review.id}`}>Details (optional)</Label>
                    <textarea
                      id={`report-desc-${review.id}`}
                      rows={2}
                      maxLength={1000}
                      value={reportDescription}
                      onChange={(e) => setReportDescription(e.target.value)}
                      className="w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground"
                    />
                  </div>

                  <div className="flex justify-end gap-2">
                    <DialogClose asChild>
                      <Button type="button" variant="outline" size="sm">
                        Cancel
                      </Button>
                    </DialogClose>
                    <Button
                      type="button"
                      variant="destructive"
                      size="sm"
                      disabled={reportReview.isPending}
                      onClick={handleReportSubmit}
                    >
                      Submit Report
                    </Button>
                  </div>
                </div>
              </DialogContent>
            </Dialog>
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}
