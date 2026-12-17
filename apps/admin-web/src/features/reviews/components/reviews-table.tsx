import * as React from "react";
import { Link } from "react-router-dom";
import { Eye, MessageSquareText, ShieldCheck, Star } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import type { AdminReviewResponse } from "@/features/reviews/types/review.types";
import { formatDate } from "@/lib/utils";

interface ReviewsTableProps {
  reviews: AdminReviewResponse[];
  isLoading: boolean;
}

function getModerationVariant(
  status: string,
): "default" | "secondary" | "success" | "warning" | "destructive" {
  switch (status.toLowerCase()) {
    case "approved":
      return "success";
    case "pending":
      return "warning";
    case "rejected":
    case "hidden":
      return "destructive";
    default:
      return "secondary";
  }
}

export function ReviewsTable({
  reviews,
  isLoading,
}: ReviewsTableProps): React.JSX.Element {
  if (isLoading) {
    return (
      <div className="space-y-3" aria-label="Loading reviews">
        <Skeleton className="h-14 w-full" />
        <Skeleton className="h-14 w-full" />
        <Skeleton className="h-14 w-full" />
      </div>
    );
  }

  if (reviews.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-border bg-card py-12 text-center">
        <MessageSquareText
          className="mb-3 h-10 w-10 text-muted-foreground/60"
          aria-hidden="true"
        />
        <p className="text-base font-semibold text-foreground">No reviews found</p>
        <p className="mt-1 text-sm text-muted-foreground">
          Adjust your moderation status filter or product ID filter.
        </p>
      </div>
    );
  }

  return (
    <>
      {/* Mobile cards */}
      <div className="space-y-3 md:hidden">
        {reviews.map((review) => (
          <div
            key={review.id}
            className="space-y-2.5 rounded-xl border border-border bg-card p-4 shadow-xs"
          >
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <p className="truncate font-semibold text-foreground">{review.title}</p>
                <div className="mt-0.5 flex items-center gap-1.5 text-xs text-muted-foreground">
                  <Star className="h-3.5 w-3.5 text-amber-500" aria-hidden="true" />
                  <span>{review.rating}/5</span>
                  {review.is_verified_purchase ? (
                    <Badge variant="success">Verified</Badge>
                  ) : null}
                </div>
              </div>
              <Badge variant={getModerationVariant(review.moderation_status)}>
                {review.moderation_status}
              </Badge>
            </div>

            <p className="line-clamp-2 text-xs text-muted-foreground">{review.comment}</p>

            <div className="flex items-center justify-between border-t border-border pt-2.5 text-xs text-muted-foreground">
              <span>Reports: {review.reported_count}</span>
              <Button asChild variant="outline" size="sm">
                <Link to={`/reviews/${review.id}`}>
                  <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Moderate</span>
                </Link>
              </Button>
            </div>
          </div>
        ))}
      </div>

      {/* Desktop table */}
      <div className="hidden overflow-x-auto rounded-xl border border-border bg-card md:block">
        <table className="w-full border-collapse text-left text-sm">
          <thead>
            <tr className="border-b border-border bg-muted/40 text-xs font-medium text-muted-foreground">
              <th className="px-4 py-3">Review</th>
              <th className="px-4 py-3">Rating</th>
              <th className="px-4 py-3">Verified</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3 text-right">Reports</th>
              <th className="px-4 py-3">Created</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {reviews.map((review) => (
              <tr key={review.id} className="hover:bg-muted/30">
                <td className="max-w-xs px-4 py-3">
                  <p className="truncate font-medium text-foreground">{review.title}</p>
                  <p className="truncate text-xs text-muted-foreground">{review.comment}</p>
                </td>
                <td className="px-4 py-3">
                  <span className="inline-flex items-center gap-1 text-sm font-medium">
                    <Star className="h-3.5 w-3.5 text-amber-500" aria-hidden="true" />
                    {review.rating}/5
                  </span>
                </td>
                <td className="px-4 py-3">
                  {review.is_verified_purchase ? (
                    <Badge variant="success" className="gap-1">
                      <ShieldCheck className="h-3 w-3" aria-hidden="true" />
                      <span>Verified</span>
                    </Badge>
                  ) : (
                    <span className="text-xs text-muted-foreground">No</span>
                  )}
                </td>
                <td className="px-4 py-3">
                  <Badge variant={getModerationVariant(review.moderation_status)}>
                    {review.moderation_status}
                  </Badge>
                </td>
                <td className="px-4 py-3 text-right">
                  {review.reported_count > 0 ? (
                    <Badge variant="destructive">{review.reported_count}</Badge>
                  ) : (
                    <span className="text-muted-foreground">0</span>
                  )}
                </td>
                <td className="px-4 py-3 text-xs text-muted-foreground">
                  {formatDate(review.created_at)}
                </td>
                <td className="px-4 py-3 text-right">
                  <Button asChild variant="outline" size="sm">
                    <Link to={`/reviews/${review.id}`}>
                      <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>Moderate</span>
                    </Link>
                  </Button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
