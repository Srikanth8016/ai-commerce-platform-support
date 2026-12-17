import * as React from "react";
import { Link, useParams } from "react-router-dom";
import { isAxiosError } from "axios";
import { AlertCircle, ArrowLeft, CheckCircle2, Package, RefreshCw } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useMyRefunds, useOrder } from "@/features/orders/hooks/use-order";
import { RefundStatusCard } from "@/features/refunds/components/refund-status";
import { RETURN_STATUS_VARIANT } from "@/features/returns/components/return-card";
import { useCancelReturn } from "@/features/returns/hooks/use-create-return";
import { useReturnDetail } from "@/features/returns/hooks/use-return-detail";
import { formatDate } from "@/lib/utils";

export function ReturnDetailsPage(): React.JSX.Element {
  const { returnId } = useParams<{ returnId: string }>();
  const {
    data: returnReq,
    isLoading,
    isError,
    error,
    refetch,
  } = useReturnDetail(returnId);
  const { data: order } = useOrder(returnReq?.order_id);
  const { data: refundsPage } = useMyRefunds(Boolean(returnReq));
  const cancelReturn = useCancelReturn();

  if (isLoading) {
    return (
      <div className="space-y-6" aria-label="Loading return details">
        <Skeleton className="h-8 w-56" />
        <div className="grid gap-8 lg:grid-cols-[1fr_340px]">
          <Skeleton className="h-64 w-full rounded-xl" />
          <Skeleton className="h-56 w-full rounded-xl" />
        </div>
      </div>
    );
  }

  const isNotFound =
    isAxiosError(error) &&
    (error.response?.status === 404 ||
      error.response?.status === 403 ||
      error.response?.status === 422);

  if (isNotFound || (!isError && !returnReq)) {
    return (
      <div className="flex flex-col items-center justify-center rounded-xl border border-border bg-card px-6 py-16 text-center">
        <Package className="h-12 w-12 text-muted-foreground" aria-hidden="true" />
        <h1 className="mt-4 text-2xl font-bold text-foreground">Return request not found</h1>
        <p className="mt-2 max-w-md text-sm text-muted-foreground">
          The requested return could not be found.
        </p>
        <Button asChild className="mt-6">
          <Link to="/account/returns">Back to Returns</Link>
        </Button>
      </div>
    );
  }

  if (isError || !returnReq) {
    return (
      <div
        role="alert"
        className="flex flex-col items-center justify-center rounded-xl border border-border bg-card px-6 py-16 text-center"
      >
        <AlertCircle className="h-12 w-12 text-destructive" aria-hidden="true" />
        <h1 className="mt-4 text-xl font-bold text-foreground">Unable to load return</h1>
        <Button type="button" variant="outline" className="mt-5" onClick={() => void refetch()}>
          <RefreshCw className="h-4 w-4" aria-hidden="true" />
          <span>Retry</span>
        </Button>
      </div>
    );
  }

  const returnRefunds = (refundsPage?.items ?? []).filter(
    (r) => r.return_request_id === returnReq.id,
  );
  const canCancel = returnReq.status === "requested" || returnReq.status === "approved";

  return (
    <div className="space-y-8">
      <div className="flex flex-col gap-4 border-b border-border pb-6 sm:flex-row sm:items-start sm:justify-between">
        <div className="space-y-2">
          <Link
            to="/account/returns"
            className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
          >
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>Returns &amp; Refunds</span>
          </Link>
          <h1 className="font-mono text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
            {returnReq.return_number}
          </h1>
          <p className="text-sm text-muted-foreground">
            Requested on {formatDate(returnReq.requested_at)} &middot;{" "}
            <Link
              to={`/account/orders/${returnReq.order_id}`}
              className="font-medium text-accent hover:underline"
            >
              Order {order?.order_number ?? returnReq.order_id}
            </Link>
          </p>
          <div className="flex flex-wrap gap-2 pt-1">
            <Badge variant={RETURN_STATUS_VARIANT[returnReq.status]} className="capitalize">
              {returnReq.status.replace(/_/g, " ")}
            </Badge>
            <Badge variant="secondary" className="capitalize">
              Reason: {returnReq.return_reason.replace(/_/g, " ")}
            </Badge>
          </div>
        </div>

        {canCancel ? (
          <Button
            type="button"
            variant="destructive"
            size="sm"
            disabled={cancelReturn.isPending}
            onClick={() => cancelReturn.mutate({ returnId: returnReq.id })}
          >
            Cancel return request
          </Button>
        ) : null}
      </div>

      <div className="grid gap-8 lg:grid-cols-[1fr_340px]">
        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="text-lg">Returned Items</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {returnReq.items.map((item) => {
                const orderItem = order?.items.find((oi) => oi.id === item.order_item_id);
                return (
                  <div
                    key={item.id}
                    className="flex flex-col justify-between gap-2 rounded-lg border border-border p-3.5 text-sm sm:flex-row sm:items-center"
                  >
                    <div>
                      <p className="font-semibold text-foreground">
                        {orderItem?.product_name_snapshot ?? `Order item ${item.order_item_id}`}
                      </p>
                      {orderItem?.variant_name_snapshot ? (
                        <p className="text-xs text-muted-foreground">
                          Option: {orderItem.variant_name_snapshot}
                        </p>
                      ) : null}
                    </div>
                    <div className="text-xs text-muted-foreground sm:text-right">
                      <p>Requested: {item.quantity_requested}</p>
                      {item.quantity_approved > 0 ? (
                        <p>Approved: {item.quantity_approved}</p>
                      ) : null}
                    </div>
                  </div>
                );
              })}

              {returnReq.customer_description ? (
                <div className="border-t border-border pt-3 text-sm">
                  <p className="text-xs font-medium text-muted-foreground">Your notes</p>
                  <p className="mt-1 text-foreground">{returnReq.customer_description}</p>
                </div>
              ) : null}

              {returnReq.rejection_reason ? (
                <div className="rounded-lg border border-destructive/30 bg-destructive/10 p-3 text-xs text-destructive">
                  Rejection reason: {returnReq.rejection_reason}
                </div>
              ) : null}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-lg">Return Status History</CardTitle>
            </CardHeader>
            <CardContent>
              {returnReq.status_history.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  Current status: <span className="font-medium capitalize text-foreground">{returnReq.status.replace(/_/g, " ")}</span>
                </p>
              ) : (
                <ol className="space-y-4 border-l-2 border-border pl-5">
                  {returnReq.status_history.map((entry) => (
                    <li key={entry.id} className="relative space-y-1">
                      <CheckCircle2
                        className="absolute -left-[27px] top-0.5 h-4 w-4 bg-card text-accent"
                        aria-hidden="true"
                      />
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge variant="secondary" className="capitalize">
                          {entry.new_status.replace(/_/g, " ")}
                        </Badge>
                        <span className="text-xs text-muted-foreground">
                          {formatDate(entry.created_at)}
                        </span>
                      </div>
                      {entry.reason ? (
                        <p className="text-xs text-foreground">{entry.reason}</p>
                      ) : null}
                    </li>
                  ))}
                </ol>
              )}
            </CardContent>
          </Card>
        </div>

        <RefundStatusCard refunds={returnRefunds} />
      </div>
    </div>
  );
}
