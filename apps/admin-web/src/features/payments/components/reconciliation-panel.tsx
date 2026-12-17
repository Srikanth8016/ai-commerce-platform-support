import * as React from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, CheckCircle2, RefreshCw, ShieldAlert } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { usePaymentReconciliationReport } from "@/features/payments/hooks/use-payments";
import { formatDateTime } from "@/lib/utils";

interface ReconciliationPanelProps {
  canReconcile: boolean;
}

export function ReconciliationPanel({
  canReconcile,
}: ReconciliationPanelProps): React.JSX.Element {
  const reportQuery = usePaymentReconciliationReport(canReconcile, 30);

  if (!canReconcile) {
    return (
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Payment Reconciliation</CardTitle>
          <CardDescription>
            Requires <code className="rounded bg-muted px-1 py-0.5 text-xs">payments:reconcile</code>{" "}
            permission.
          </CardDescription>
        </CardHeader>
      </Card>
    );
  }

  const report = reportQuery.data;
  const mismatches = report
    ? [
        ...report.provider_captured_local_pending,
        ...report.local_captured_provider_failed,
      ]
    : [];

  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <ShieldAlert className="h-4 w-4 text-accent" aria-hidden="true" />
            <CardTitle className="text-base">Non-Destructive Reconciliation</CardTitle>
          </div>
          <div className="flex items-center gap-2">
            {report ? (
              <Badge variant={report.total_discrepancies > 0 ? "destructive" : "success"}>
                {report.total_discrepancies} discrepancies
              </Badge>
            ) : null}
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => void reportQuery.refetch()}
              disabled={reportQuery.isFetching}
            >
              <RefreshCw
                className={reportQuery.isFetching ? "h-3.5 w-3.5 animate-spin" : "h-3.5 w-3.5"}
                aria-hidden="true"
              />
              <span>Refresh</span>
            </Button>
          </div>
        </div>
        <CardDescription>
          GET /api/v1/admin/payments/reconciliation
          {report ? ` · Generated ${formatDateTime(report.generated_at)}` : ""}
        </CardDescription>
      </CardHeader>

      <CardContent>
        {reportQuery.isLoading ? (
          <Skeleton className="h-20 w-full" />
        ) : reportQuery.isError || !report ? (
          <p className="text-sm text-destructive">
            Failed to generate reconciliation report.
          </p>
        ) : (
          <div className="space-y-4">
            <div className="flex flex-wrap gap-2 text-xs">
              <Badge variant="secondary">
                Stale pending: {report.stale_pending_payments}
              </Badge>
              <Badge variant="secondary">
                Unprocessed webhooks: {report.unprocessed_webhook_events}
              </Badge>
              <Badge variant="secondary">
                Duplicate provider IDs: {report.duplicate_provider_payment_ids.length}
              </Badge>
            </div>

            {mismatches.length === 0 ? (
              <div className="flex items-center gap-2 text-sm text-emerald-700">
                <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span>No provider vs. local payment discrepancies detected.</span>
              </div>
            ) : (
              <ul className="space-y-2 text-xs">
                {mismatches.map((item, idx) => (
                  <li
                    key={`${item.payment_id ?? idx}-${item.category}`}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-destructive/30 bg-red-50/40 p-3"
                  >
                    <div className="flex items-start gap-2">
                      <AlertTriangle
                        className="mt-0.5 h-3.5 w-3.5 shrink-0 text-destructive"
                        aria-hidden="true"
                      />
                      <div>
                        <p className="font-medium text-foreground">{item.detail}</p>
                        <p className="text-muted-foreground">
                          {item.provider} · Local: {item.local_status ?? "—"} · Provider:{" "}
                          {item.provider_status ?? "—"}
                        </p>
                      </div>
                    </div>
                    {item.payment_id ? (
                      <Link
                        to={`/payments/${item.payment_id}`}
                        className="font-medium text-accent hover:underline"
                      >
                        Inspect Payment
                      </Link>
                    ) : null}
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
