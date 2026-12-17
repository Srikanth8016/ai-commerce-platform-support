import * as React from "react";
import { Link, useParams } from "react-router-dom";
import { AlertCircle, ArrowLeft, History } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/features/auth/hooks/use-auth";
import { OrderStatusBadge } from "@/features/orders/components/order-status-badge";
import { ReturnWorkflowPanel } from "@/features/returns/components/return-workflow-panel";
import { useAdminReturnDetail } from "@/features/returns/hooks/use-returns";
import { formatDateTime } from "@/lib/utils";

export function ReturnDetailsPage(): React.JSX.Element {
  const { returnId = "" } = useParams<{ returnId: string }>();
  const { hasPermission } = useAuth();

  const canManageReturns = hasPermission("returns:manage");
  const canIssueRefunds = hasPermission("refunds:issue");
  const canReadOrders = hasPermission("orders:read");

  const returnQuery = useAdminReturnDetail(returnId);
  const ret = returnQuery.data;

  return (
    <div className="space-y-6">
      <div>
        <Button asChild variant="ghost" size="sm" className="-ml-2 mb-2">
          <Link to="/returns">
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>Back to Returns</span>
          </Link>
        </Button>
      </div>

      {returnQuery.isLoading ? (
        <div className="space-y-4">
          <Skeleton className="h-10 w-64" />
          <Skeleton className="h-64 w-full" />
        </div>
      ) : returnQuery.isError || !ret ? (
        <div className="flex items-center gap-2 rounded-xl border border-destructive/30 bg-red-50/60 p-4 text-sm text-destructive">
          <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>Return request not found or failed to load.</span>
        </div>
      ) : (
        <>
          <div className="flex flex-col gap-3 border-b border-border pb-6 sm:flex-row sm:items-center sm:justify-between">
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="text-2xl font-bold tracking-tight text-foreground">
                  {ret.return_number}
                </h1>
                <OrderStatusBadge status={ret.status} />
              </div>
              <p className="text-xs text-muted-foreground">
                Requested: {formatDateTime(ret.requested_at)} · Order:{" "}
                {canReadOrders ? (
                  <Link
                    to={`/orders/${ret.order_id}`}
                    className="font-mono text-accent hover:underline"
                  >
                    {ret.order_id}
                  </Link>
                ) : (
                  <span className="font-mono">{ret.order_id}</span>
                )}
              </p>
            </div>
          </div>

          <div className="grid gap-6 lg:grid-cols-3">
            <div className="space-y-6 lg:col-span-2">
              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Requested Return Items</CardTitle>
                  <CardDescription>
                    Reason: {ret.return_reason.replace(/_/g, " ")}
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-4">
                  {ret.customer_description ? (
                    <p className="rounded-lg border border-border bg-muted/30 p-3 text-sm text-foreground">
                      Customer note: {ret.customer_description}
                    </p>
                  ) : null}

                  <div className="overflow-x-auto">
                    <table className="w-full border-collapse text-left text-sm">
                      <thead>
                        <tr className="border-b border-border text-xs font-medium text-muted-foreground">
                          <th className="py-2 pr-4">Order Item ID</th>
                          <th className="py-2 pr-4 text-right">Requested</th>
                          <th className="py-2 pr-4 text-right">Approved</th>
                          <th className="py-2 pr-4 text-right">Received</th>
                          <th className="py-2 pr-4 text-right">Accepted</th>
                          <th className="py-2">Condition</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-border">
                        {ret.items.map((item) => (
                          <tr key={item.id}>
                            <td className="py-2.5 pr-4 font-mono text-xs">
                              {item.order_item_id}
                            </td>
                            <td className="py-2.5 pr-4 text-right">
                              {item.quantity_requested}
                            </td>
                            <td className="py-2.5 pr-4 text-right">
                              {item.quantity_approved}
                            </td>
                            <td className="py-2.5 pr-4 text-right">
                              {item.quantity_received}
                            </td>
                            <td className="py-2.5 pr-4 text-right">
                              {item.quantity_accepted}
                            </td>
                            <td className="py-2.5 text-xs text-muted-foreground">
                              {item.condition || "—"}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <div className="flex items-center gap-2">
                    <History className="h-4 w-4 text-accent" aria-hidden="true" />
                    <CardTitle className="text-base">Return Status History</CardTitle>
                  </div>
                </CardHeader>
                <CardContent>
                  {ret.status_history.length === 0 ? (
                    <p className="text-sm text-muted-foreground">No history recorded.</p>
                  ) : (
                    <ol className="space-y-3">
                      {ret.status_history.map((h) => (
                        <li
                          key={h.id}
                          className="border-l-2 border-border pl-4 text-xs"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <div className="flex items-center gap-1.5">
                              {h.previous_status ? (
                                <>
                                  <Badge variant="secondary">{h.previous_status}</Badge>
                                  <span>→</span>
                                </>
                              ) : null}
                              <Badge variant="default">{h.new_status}</Badge>
                            </div>
                            <span className="text-muted-foreground">
                              {formatDateTime(h.created_at)}
                            </span>
                          </div>
                          {h.reason ? <p className="mt-1">Reason: {h.reason}</p> : null}
                          {h.notes ? (
                            <p className="text-muted-foreground">Notes: {h.notes}</p>
                          ) : null}
                        </li>
                      ))}
                    </ol>
                  )}
                </CardContent>
              </Card>
            </div>

            <ReturnWorkflowPanel
              returnRequest={ret}
              canManageReturns={canManageReturns}
              canIssueRefunds={canIssueRefunds}
            />
          </div>
        </>
      )}
    </div>
  );
}
