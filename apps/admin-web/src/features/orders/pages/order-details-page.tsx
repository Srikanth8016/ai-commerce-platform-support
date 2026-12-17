import * as React from "react";
import { Link, useParams } from "react-router-dom";
import { AlertCircle, ArrowLeft, MapPin, User as UserIcon } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/features/auth/hooks/use-auth";
import { ShipmentSection } from "@/features/fulfilment/components/shipment-section";
import { OrderStatusActions } from "@/features/orders/components/order-status-actions";
import { OrderStatusBadge } from "@/features/orders/components/order-status-badge";
import { OrderTimeline } from "@/features/orders/components/order-timeline";
import { useAdminOrderDetail } from "@/features/orders/hooks/use-orders";
import { formatCurrency, formatDateTime } from "@/lib/utils";

export function OrderDetailsPage(): React.JSX.Element {
  const { orderId = "" } = useParams<{ orderId: string }>();
  const { hasPermission } = useAuth();

  const canManageOrders = hasPermission("orders:manage");
  const canReadShipping = hasPermission("shipping:read");
  const canManageShipping = hasPermission("shipping:manage");
  const canManageUsers = hasPermission("admin:users:manage");

  const orderQuery = useAdminOrderDetail(orderId);
  const order = orderQuery.data;

  return (
    <div className="space-y-6">
      <div>
        <Button asChild variant="ghost" size="sm" className="-ml-2 mb-2">
          <Link to="/orders">
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>Back to Orders</span>
          </Link>
        </Button>
      </div>

      {orderQuery.isLoading ? (
        <div className="space-y-4">
          <Skeleton className="h-10 w-64" />
          <Skeleton className="h-64 w-full" />
        </div>
      ) : orderQuery.isError || !order ? (
        <div className="flex items-center gap-2 rounded-xl border border-destructive/30 bg-red-50/60 p-4 text-sm text-destructive">
          <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>Order not found or failed to load.</span>
        </div>
      ) : (
        <>
          <div className="flex flex-col gap-3 border-b border-border pb-6 sm:flex-row sm:items-center sm:justify-between">
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="text-2xl font-bold tracking-tight text-foreground">
                  {order.order_number}
                </h1>
                <OrderStatusBadge status={order.status} />
                <OrderStatusBadge status={order.payment_status} />
                <OrderStatusBadge status={order.fulfillment_status} />
                {order.refund_required ? (
                  <Badge variant="destructive">Refund Required</Badge>
                ) : null}
              </div>
              <p className="text-xs text-muted-foreground">
                Placed: {formatDateTime(order.created_at)} · Updated:{" "}
                {formatDateTime(order.updated_at)}
              </p>
            </div>

            <div className="text-left sm:text-right">
              <p className="text-xs text-muted-foreground">Order Total</p>
              <p className="text-2xl font-bold text-foreground">
                {formatCurrency(order.total_amount, order.currency)}
              </p>
            </div>
          </div>

          <div className="grid gap-6 lg:grid-cols-3">
            <div className="space-y-6 lg:col-span-2">
              {/* Ordered Items */}
              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Ordered Items</CardTitle>
                  <CardDescription>
                    {order.items.length} line item{order.items.length === 1 ? "" : "s"}
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <div className="overflow-x-auto">
                    <table className="w-full border-collapse text-left text-sm">
                      <thead>
                        <tr className="border-b border-border text-xs font-medium text-muted-foreground">
                          <th className="py-2 pr-4">Product</th>
                          <th className="py-2 pr-4">SKU</th>
                          <th className="py-2 pr-4 text-right">Qty</th>
                          <th className="py-2 pr-4 text-right">Unit Price</th>
                          <th className="py-2 text-right">Line Total</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-border">
                        {order.items.map((item) => (
                          <tr key={item.id}>
                            <td className="py-3 pr-4">
                              <p className="font-medium text-foreground">
                                {item.product_name_snapshot}
                              </p>
                              {item.variant_name_snapshot ? (
                                <p className="text-xs text-muted-foreground">
                                  {item.variant_name_snapshot}
                                </p>
                              ) : null}
                            </td>
                            <td className="py-3 pr-4 font-mono text-xs text-muted-foreground">
                              {item.sku_snapshot}
                            </td>
                            <td className="py-3 pr-4 text-right">{item.quantity}</td>
                            <td className="py-3 pr-4 text-right text-muted-foreground">
                              {formatCurrency(item.unit_price, item.currency)}
                            </td>
                            <td className="py-3 text-right font-medium text-foreground">
                              {formatCurrency(item.line_subtotal, item.currency)}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>

                  {/* Price Breakdown */}
                  <div className="mt-4 space-y-1.5 border-t border-border pt-4 text-sm">
                    <div className="flex justify-between text-muted-foreground">
                      <span>Subtotal</span>
                      <span>{formatCurrency(order.subtotal, order.currency)}</span>
                    </div>
                    <div className="flex justify-between text-muted-foreground">
                      <span>Discount</span>
                      <span>-{formatCurrency(order.discount_amount, order.currency)}</span>
                    </div>
                    <div className="flex justify-between text-muted-foreground">
                      <span>Tax</span>
                      <span>{formatCurrency(order.tax_amount, order.currency)}</span>
                    </div>
                    <div className="flex justify-between text-muted-foreground">
                      <span>Shipping ({order.shipping_method || "standard"})</span>
                      <span>{formatCurrency(order.shipping_amount, order.currency)}</span>
                    </div>
                    <div className="flex justify-between border-t border-border pt-2 font-semibold text-foreground">
                      <span>Total ({order.currency})</span>
                      <span>{formatCurrency(order.total_amount, order.currency)}</span>
                    </div>
                  </div>
                </CardContent>
              </Card>

              {/* Fulfilment & Shipments */}
              <ShipmentSection
                order={order}
                canReadShipping={canReadShipping}
                canManageShipping={canManageShipping}
              />

              {/* Status Audit History */}
              <OrderTimeline history={order.status_history} />
            </div>

            <div className="space-y-6">
              {/* Order Status Transitions */}
              <OrderStatusActions order={order} canManage={canManageOrders} />

              {/* Customer & Delivery Address */}
              <Card>
                <CardHeader>
                  <div className="flex items-center gap-2">
                    <UserIcon className="h-4 w-4 text-accent" aria-hidden="true" />
                    <CardTitle className="text-base">Customer &amp; Delivery</CardTitle>
                  </div>
                </CardHeader>
                <CardContent className="space-y-3 text-sm">
                  <div>
                    <p className="font-medium text-foreground">
                      {order.shipping_address_snapshot?.full_name || "Customer"}
                    </p>
                    <p className="font-mono text-xs text-muted-foreground">
                      User ID:{" "}
                      {canManageUsers ? (
                        <Link
                          to={`/customers/${order.user_id}`}
                          className="text-accent hover:underline"
                        >
                          {order.user_id}
                        </Link>
                      ) : (
                        order.user_id
                      )}
                    </p>
                  </div>

                  <div className="flex items-start gap-2 border-t border-border pt-3 text-xs text-muted-foreground">
                    <MapPin className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                    <div className="space-y-0.5">
                      <p>{order.shipping_address_snapshot?.line1}</p>
                      {order.shipping_address_snapshot?.line2 ? (
                        <p>{order.shipping_address_snapshot.line2}</p>
                      ) : null}
                      <p>
                        {order.shipping_address_snapshot?.city},{" "}
                        {order.shipping_address_snapshot?.state}{" "}
                        {order.shipping_address_snapshot?.postal_code}
                      </p>
                      <p>{order.shipping_address_snapshot?.country}</p>
                    </div>
                  </div>

                  {order.customer_notes ? (
                    <div className="border-t border-border pt-3 text-xs">
                      <p className="font-medium text-foreground">Customer notes:</p>
                      <p className="mt-0.5 text-muted-foreground">{order.customer_notes}</p>
                    </div>
                  ) : null}
                </CardContent>
              </Card>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
