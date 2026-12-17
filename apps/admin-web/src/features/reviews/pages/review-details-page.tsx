import * as React from "react";
import { Link, useParams } from "react-router-dom";
import { AlertCircle, ArrowLeft, History, ShieldCheck, Star } from "lucide-react";
import { toast } from "sonner";

import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/features/auth/hooks/use-auth";
import {
  useApproveReview,
  useHideReview,
  useRejectReview,
  useRestoreReview,
} from "@/features/reviews/hooks/use-review-moderation";
import { useAdminReviewDetail } from "@/features/reviews/hooks/use-reviews";
import { extractApiError } from "@/lib/api-client";
import { formatDateTime } from "@/lib/utils";

export function ReviewDetailsPage(): React.JSX.Element {
  const { reviewId = "" } = useParams<{ reviewId: string }>();
  const { hasPermission } = useAuth();
  const canModerate = hasPermission("reviews:moderate");

  const reviewQuery = useAdminReviewDetail(reviewId);
  const approveMutation = useApproveReview(reviewId);
  const rejectMutation = useRejectReview(reviewId);
  const hideMutation = useHideReview(reviewId);
  const restoreMutation = useRestoreReview(reviewId);

  const [reason, setReason] = React.useState("");
  const [confirmAction, setConfirmAction] = React.useState<"reject" | "hide" | null>(null);

  const review = reviewQuery.data;
  const anyPending =
    approveMutation.isPending ||
    rejectMutation.isPending ||
    hideMutation.isPending ||
    restoreMutation.isPending;

  const handleApprove = async (): Promise<void> => {
    try {
      await approveMutation.mutateAsync({ reason: reason.trim() || "Approved by moderator" });
      toast.success("Review approved.");
      setReason("");
    } catch (error) {
      toast.error(extractApiError(error).message);
    }
  };

  const handleRestore = async (): Promise<void> => {
    try {
      await restoreMutation.mutateAsync({ reason: reason.trim() || "Restored by moderator" });
      toast.success("Review restored to approved.");
      setReason("");
    } catch (error) {
      toast.error(extractApiError(error).message);
    }
  };

  const handleConfirmReasonAction = async (): Promise<void> => {
    if (reason.trim().length < 3) {
      toast.error("Moderation reason must be at least 3 characters.");
      return;
    }
    try {
      if (confirmAction === "reject") {
        await rejectMutation.mutateAsync({ reason: reason.trim() });
        toast.success("Review rejected.");
      } else if (confirmAction === "hide") {
        await hideMutation.mutateAsync({ reason: reason.trim() });
        toast.success("Review hidden from public visibility.");
      }
      setConfirmAction(null);
      setReason("");
    } catch (error) {
      toast.error(extractApiError(error).message);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <Button asChild variant="ghost" size="sm" className="-ml-2 mb-2">
          <Link to="/reviews">
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>Back to Reviews</span>
          </Link>
        </Button>
      </div>

      {reviewQuery.isLoading ? (
        <div className="space-y-4">
          <Skeleton className="h-10 w-64" />
          <Skeleton className="h-48 w-full" />
        </div>
      ) : reviewQuery.isError || !review ? (
        <div className="flex items-center gap-2 rounded-xl border border-destructive/30 bg-red-50/60 p-4 text-sm text-destructive">
          <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>Review not found or failed to load.</span>
        </div>
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="space-y-6 lg:col-span-2">
            <Card>
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Star className="h-4 w-4 text-amber-500" aria-hidden="true" />
                    <CardTitle className="text-lg">{review.title}</CardTitle>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge>{review.moderation_status}</Badge>
                    {review.is_verified_purchase ? (
                      <Badge variant="success" className="gap-1">
                        <ShieldCheck className="h-3 w-3" aria-hidden="true" />
                        <span>Verified Purchase</span>
                      </Badge>
                    ) : null}
                  </div>
                </div>
                <CardDescription>
                  Rating: {review.rating}/5 · Helpful: {review.helpful_count} · Unhelpful:{" "}
                  {review.unhelpful_count} · Reports: {review.reported_count}
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <p className="whitespace-pre-line text-sm text-foreground">
                  {review.comment}
                </p>
                <div className="flex flex-wrap gap-4 border-t border-border pt-3 text-xs text-muted-foreground">
                  <span>
                    Product:{" "}
                    <Link
                      to={`/products/${review.product_id}/edit`}
                      className="font-mono text-accent hover:underline"
                    >
                      {review.product_id}
                    </Link>
                  </span>
                  <span>Visible: {review.is_visible ? "Yes" : "No"}</span>
                  <span>Created: {formatDateTime(review.created_at)}</span>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <div className="flex items-center gap-2">
                  <History className="h-4 w-4 text-accent" aria-hidden="true" />
                  <CardTitle className="text-base">Moderation History</CardTitle>
                </div>
              </CardHeader>
              <CardContent>
                {review.moderation_history.length === 0 ? (
                  <p className="text-sm text-muted-foreground">
                    No moderation events recorded yet.
                  </p>
                ) : (
                  <ol className="space-y-3">
                    {review.moderation_history.map((h) => (
                      <li key={h.id} className="border-l-2 border-border pl-4 text-xs">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex items-center gap-1.5">
                            {h.previous_status ? (
                              <>
                                <Badge variant="secondary">{h.previous_status}</Badge>
                                <span>→</span>
                              </>
                            ) : null}
                            <Badge>{h.new_status}</Badge>
                          </div>
                          <span className="text-muted-foreground">
                            {formatDateTime(h.created_at)}
                          </span>
                        </div>
                        {h.reason ? <p className="mt-1">Reason: {h.reason}</p> : null}
                      </li>
                    ))}
                  </ol>
                )}
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Moderation Actions</CardTitle>
              <CardDescription>
                Allowed transitions for {review.moderation_status} review
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {!canModerate ? (
                <p className="text-sm text-muted-foreground">
                  Requires{" "}
                  <code className="rounded bg-muted px-1 py-0.5 text-xs">
                    reviews:moderate
                  </code>{" "}
                  permission.
                </p>
              ) : (
                <>
                  <div className="space-y-1.5">
                    <Label htmlFor="mod-reason">
                      Moderation reason (required for reject/hide)
                    </Label>
                    <Input
                      id="mod-reason"
                      value={reason}
                      onChange={(e) => setReason(e.target.value)}
                      placeholder="e.g., Violates community guidelines"
                    />
                  </div>

                  <div className="flex flex-col gap-2">
                    {review.moderation_status === "pending" ||
                    review.moderation_status === "rejected" ? (
                      <Button
                        type="button"
                        disabled={anyPending}
                        onClick={() => void handleApprove()}
                      >
                        Approve Review
                      </Button>
                    ) : null}

                    {review.moderation_status === "pending" ? (
                      <Button
                        type="button"
                        variant="destructive"
                        disabled={anyPending}
                        onClick={() => setConfirmAction("reject")}
                      >
                        Reject Review
                      </Button>
                    ) : null}

                    {review.moderation_status === "approved" ? (
                      <Button
                        type="button"
                        variant="destructive"
                        disabled={anyPending}
                        onClick={() => setConfirmAction("hide")}
                      >
                        Hide Review
                      </Button>
                    ) : null}

                    {(review.moderation_status === "hidden" ||
                      review.moderation_status === "rejected") && (
                      <Button
                        type="button"
                        variant="outline"
                        disabled={anyPending}
                        onClick={() => void handleRestore()}
                      >
                        Restore Review
                      </Button>
                    )}
                  </div>
                </>
              )}
            </CardContent>
          </Card>

          <ConfirmDialog
            open={Boolean(confirmAction)}
            onOpenChange={(open) => {
              if (!open) setConfirmAction(null);
            }}
            title={
              confirmAction === "reject" ? "Reject review?" : "Hide review from public?"
            }
            description={`Confirm ${confirmAction === "reject" ? "rejecting" : "hiding"} this review with reason: "${reason}".`}
            confirmLabel={confirmAction === "reject" ? "Reject Review" : "Hide Review"}
            isPending={rejectMutation.isPending || hideMutation.isPending}
            onConfirm={handleConfirmReasonAction}
          />
        </div>
      )}
    </div>
  );
}
