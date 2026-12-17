import * as React from "react";
import { Link } from "react-router-dom";
import { AlertCircle, ArrowLeft, Flag, RefreshCw } from "lucide-react";
import { toast } from "sonner";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/features/auth/hooks/use-auth";
import { useResolveReviewReport } from "@/features/reviews/hooks/use-review-moderation";
import { useReviewReports } from "@/features/reviews/hooks/use-reviews";
import type { ReportStatus } from "@/features/reviews/types/review.types";
import { extractApiError } from "@/lib/api-client";
import { formatDateTime } from "@/lib/utils";

export function ReportedReviewsPage(): React.JSX.Element {
  const { hasPermission } = useAuth();
  const canModerate = hasPermission("reviews:moderate");
  const [statusFilter, setStatusFilter] = React.useState<ReportStatus | undefined>(
    "pending",
  );

  const reportsQuery = useReviewReports(statusFilter, 1, 20);
  const resolveMutation = useResolveReviewReport();

  const handleResolve = async (
    reportId: string,
    status: ReportStatus,
  ): Promise<void> => {
    try {
      await resolveMutation.mutateAsync({
        reportId,
        payload: { status },
      });
      toast.success(`Report marked as ${status.replace(/_/g, " ")}.`);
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

        <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
          Reported Reviews
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Investigate customer-flagged reviews and resolve or dismiss reports.
        </p>
      </div>

      <div className="flex flex-wrap gap-2">
        {(["pending", "reviewed", "action_taken", "dismissed"] as ReportStatus[]).map(
          (st) => (
            <Button
              key={st}
              type="button"
              size="sm"
              variant={statusFilter === st ? "default" : "outline"}
              onClick={() => setStatusFilter(st)}
            >
              {st.replace(/_/g, " ")}
            </Button>
          ),
        )}
      </div>

      {reportsQuery.isLoading ? (
        <div className="space-y-3">
          <Skeleton className="h-14 w-full" />
          <Skeleton className="h-14 w-full" />
        </div>
      ) : reportsQuery.isError ? (
        <div className="flex flex-col items-start gap-3 rounded-xl border border-destructive/30 bg-red-50/60 p-6 text-sm text-destructive">
          <div className="flex items-center gap-2 font-medium">
            <AlertCircle className="h-4 w-4" aria-hidden="true" />
            <span>Failed to load reported reviews.</span>
          </div>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => void reportsQuery.refetch()}
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Retry</span>
          </Button>
        </div>
      ) : (reportsQuery.data?.items.length ?? 0) === 0 ? (
        <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-border bg-card py-12 text-center">
          <Flag className="mb-3 h-10 w-10 text-muted-foreground/60" aria-hidden="true" />
          <p className="text-base font-semibold text-foreground">No reports found</p>
        </div>
      ) : (
        <div className="space-y-3">
          {reportsQuery.data?.items.map((report) => (
            <div
              key={report.id}
              className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-border bg-card p-4 shadow-xs"
            >
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <Badge variant="destructive">{report.reason.replace(/_/g, " ")}</Badge>
                  <Badge variant="secondary">{report.status.replace(/_/g, " ")}</Badge>
                </div>
                {report.description ? (
                  <p className="text-sm text-foreground">{report.description}</p>
                ) : null}
                <p className="text-xs text-muted-foreground">
                  Review:{" "}
                  <Link
                    to={`/reviews/${report.review_id}`}
                    className="font-mono text-accent hover:underline"
                  >
                    {report.review_id}
                  </Link>{" "}
                  · Reported: {formatDateTime(report.created_at)}
                </p>
              </div>

              {canModerate && report.status === "pending" ? (
                <div className="flex flex-wrap gap-2">
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    disabled={resolveMutation.isPending}
                    onClick={() => void handleResolve(report.id, "dismissed")}
                  >
                    Dismiss
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    disabled={resolveMutation.isPending}
                    onClick={() => void handleResolve(report.id, "action_taken")}
                  >
                    Mark Action Taken
                  </Button>
                </div>
              ) : null}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
