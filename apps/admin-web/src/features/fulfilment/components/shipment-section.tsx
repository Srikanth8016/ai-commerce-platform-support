import * as React from "react";
import { AlertCircle, PackageCheck, RefreshCw, Send, Truck, XCircle } from "lucide-react";
import { toast } from "sonner";

import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import {
  useCancelShipment,
  useCreateShipment,
  useDispatchShipment,
  useOrderShipments,
  usePackShipment,
  useRecordTrackingEvent,
} from "@/features/fulfilment/hooks/use-shipments";
import type {
  AdminShipmentResponse,
  ShipmentStatus,
} from "@/features/fulfilment/types/shipment.types";
import { OrderStatusBadge } from "@/features/orders/components/order-status-badge";
import type { AdminOrderResponse } from "@/features/orders/types/order.types";
import { extractApiError } from "@/lib/api-client";
import { formatDateTime } from "@/lib/utils";

interface ShipmentSectionProps {
  order: AdminOrderResponse;
  canReadShipping: boolean;
  canManageShipping: boolean;
}

export function ShipmentSection({
  order,
  canReadShipping,
  canManageShipping,
}: ShipmentSectionProps): React.JSX.Element {
  const shipmentsQuery = useOrderShipments(order.id, canReadShipping);
  const createShipment = useCreateShipment(order.id);
  const packShipment = usePackShipment(order.id);
  const dispatchShipment = useDispatchShipment(order.id);
  const cancelShipment = useCancelShipment(order.id);
  const recordEvent = useRecordTrackingEvent(order.id);

  const [carrierCode, setCarrierCode] = React.useState("sandbox");
  const [cancelTarget, setCancelTarget] = React.useState<AdminShipmentResponse | null>(null);
  const [eventShipmentId, setEventShipmentId] = React.useState<string | null>(null);
  const [eventStatus, setEventStatus] = React.useState<ShipmentStatus>("in_transit");
  const [eventCode, setEventCode] = React.useState("IN_TRANSIT");
  const [eventDesc, setEventDesc] = React.useState("");
  const [eventLocation, setEventLocation] = React.useState("");

  const shipments = shipmentsQuery.data?.items ?? [];

  const handleCreateShipment = async (event: React.FormEvent): Promise<void> => {
    event.preventDefault();
    if (order.items.length === 0) return;
    try {
      const created = await createShipment.mutateAsync({
        order_id: order.id,
        carrier_code: carrierCode.trim() || "sandbox",
        shipping_method: order.shipping_method,
        items: order.items.map((item) => ({
          order_item_id: item.id,
          quantity: item.quantity,
        })),
      });
      toast.success(`Shipment ${created.shipment_number} created.`);
    } catch (error) {
      toast.error(extractApiError(error).message);
    }
  };

  const handlePack = async (shipmentId: string): Promise<void> => {
    try {
      await packShipment.mutateAsync(shipmentId);
      toast.success("Shipment marked as packed.");
    } catch (error) {
      toast.error(extractApiError(error).message);
    }
  };

  const handleDispatch = async (shipmentId: string): Promise<void> => {
    try {
      await dispatchShipment.mutateAsync(shipmentId);
      toast.success("Shipment dispatched.");
    } catch (error) {
      toast.error(extractApiError(error).message);
    }
  };

  const handleConfirmCancel = async (): Promise<void> => {
    if (!cancelTarget) return;
    try {
      await cancelShipment.mutateAsync({
        shipmentId: cancelTarget.id,
        reason: "Cancelled by administrator",
      });
      toast.success(`Shipment ${cancelTarget.shipment_number} cancelled.`);
      setCancelTarget(null);
    } catch (error) {
      toast.error(extractApiError(error).message);
    }
  };

  const handleRecordEvent = async (event: React.FormEvent): Promise<void> => {
    event.preventDefault();
    if (!eventShipmentId || eventDesc.trim().length < 2) {
      toast.error("Please enter a tracking event description.");
      return;
    }
    try {
      await recordEvent.mutateAsync({
        shipmentId: eventShipmentId,
        payload: {
          status: eventStatus,
          event_code: eventCode.trim() || "TRACKING_UPDATE",
          description: eventDesc.trim(),
          location: eventLocation.trim() || null,
        },
      });
      toast.success("Tracking event recorded.");
      setEventShipmentId(null);
      setEventDesc("");
      setEventLocation("");
    } catch (error) {
      toast.error(extractApiError(error).message);
    }
  };

  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Truck className="h-4 w-4 text-accent" aria-hidden="true" />
            <CardTitle className="text-base">Fulfilment &amp; Shipments</CardTitle>
          </div>
          <OrderStatusBadge status={order.fulfillment_status} />
        </div>
        <CardDescription>
          Shipment allocation, packing, dispatch, and carrier tracking events
        </CardDescription>
      </CardHeader>

      <CardContent className="space-y-5">
        {!canReadShipping ? (
          <p className="text-sm text-muted-foreground">
            Requires <code className="rounded bg-muted px-1 py-0.5 text-xs">shipping:read</code>{" "}
            permission to view shipments.
          </p>
        ) : shipmentsQuery.isLoading ? (
          <div className="space-y-3" aria-label="Loading shipments">
            <Skeleton className="h-20 w-full" />
          </div>
        ) : shipmentsQuery.isError ? (
          <div className="flex items-center justify-between rounded-lg border border-destructive/30 bg-red-50/60 p-3 text-sm text-destructive">
            <span className="flex items-center gap-2">
              <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
              Failed to load shipments.
            </span>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => void shipmentsQuery.refetch()}
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Retry</span>
            </Button>
          </div>
        ) : (
          <>
            {shipments.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                No shipments created for this order yet.
              </p>
            ) : (
              <div className="space-y-4">
                {shipments.map((shipment) => (
                  <div
                    key={shipment.id}
                    className="space-y-3 rounded-lg border border-border p-4"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div>
                        <p className="font-semibold text-foreground">
                          {shipment.shipment_number}
                        </p>
                        <p className="text-xs text-muted-foreground">
                          Carrier: {shipment.carrier_code.toUpperCase()} · Method:{" "}
                          {shipment.shipping_method}
                        </p>
                        {shipment.tracking_number ? (
                          <p className="mt-0.5 font-mono text-xs text-foreground">
                            Tracking: {shipment.tracking_number}
                          </p>
                        ) : null}
                      </div>
                      <OrderStatusBadge status={shipment.status} />
                    </div>

                    {canManageShipping ? (
                      <div className="flex flex-wrap gap-2">
                        {shipment.status === "pending" ||
                        shipment.status === "ready_to_ship" ? (
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            disabled={packShipment.isPending}
                            onClick={() => void handlePack(shipment.id)}
                          >
                            <PackageCheck className="h-3.5 w-3.5" aria-hidden="true" />
                            <span>Mark Packed</span>
                          </Button>
                        ) : null}

                        {shipment.status === "packed" ? (
                          <Button
                            type="button"
                            size="sm"
                            disabled={dispatchShipment.isPending}
                            onClick={() => void handleDispatch(shipment.id)}
                          >
                            <Send className="h-3.5 w-3.5" aria-hidden="true" />
                            <span>Dispatch Shipment</span>
                          </Button>
                        ) : null}

                        {shipment.status === "pending" ||
                        shipment.status === "ready_to_ship" ||
                        shipment.status === "packed" ? (
                          <Button
                            type="button"
                            size="sm"
                            variant="ghost"
                            className="text-destructive hover:bg-red-50"
                            disabled={cancelShipment.isPending}
                            onClick={() => setCancelTarget(shipment)}
                          >
                            <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
                            <span>Cancel Shipment</span>
                          </Button>
                        ) : null}

                        {shipment.status === "dispatched" ||
                        shipment.status === "in_transit" ||
                        shipment.status === "out_for_delivery" ? (
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            onClick={() =>
                              setEventShipmentId(
                                eventShipmentId === shipment.id ? null : shipment.id,
                              )
                            }
                          >
                            <span>Add Tracking Event</span>
                          </Button>
                        ) : null}
                      </div>
                    ) : null}

                    {eventShipmentId === shipment.id ? (
                      <form
                        onSubmit={handleRecordEvent}
                        className="grid gap-3 rounded-lg border border-border bg-muted/30 p-3 sm:grid-cols-2"
                      >
                        <div className="space-y-1">
                          <Label htmlFor="track-status">Status</Label>
                          <select
                            id="track-status"
                            value={eventStatus}
                            onChange={(e) =>
                              setEventStatus(e.target.value as ShipmentStatus)
                            }
                            className="flex h-9 w-full rounded-md border border-input bg-card px-2.5 text-xs"
                          >
                            <option value="in_transit">In Transit</option>
                            <option value="out_for_delivery">Out for Delivery</option>
                            <option value="delivered">Delivered</option>
                            <option value="delivery_failed">Delivery Failed</option>
                          </select>
                        </div>
                        <div className="space-y-1">
                          <Label htmlFor="track-code">Event code</Label>
                          <Input
                            id="track-code"
                            value={eventCode}
                            onChange={(e) => setEventCode(e.target.value)}
                          />
                        </div>
                        <div className="space-y-1 sm:col-span-2">
                          <Label htmlFor="track-desc">Description *</Label>
                          <Input
                            id="track-desc"
                            value={eventDesc}
                            onChange={(e) => setEventDesc(e.target.value)}
                            placeholder="Arrived at regional sorting hub"
                          />
                        </div>
                        <div className="space-y-1 sm:col-span-2">
                          <Label htmlFor="track-loc">Location (optional)</Label>
                          <Input
                            id="track-loc"
                            value={eventLocation}
                            onChange={(e) => setEventLocation(e.target.value)}
                            placeholder="Bengaluru Hub"
                          />
                        </div>
                        <div className="flex justify-end gap-2 sm:col-span-2">
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            onClick={() => setEventShipmentId(null)}
                          >
                            Cancel
                          </Button>
                          <Button
                            type="submit"
                            size="sm"
                            disabled={recordEvent.isPending}
                          >
                            {recordEvent.isPending ? "Saving..." : "Save Event"}
                          </Button>
                        </div>
                      </form>
                    ) : null}

                    {shipment.tracking_events.length > 0 ? (
                      <ul className="space-y-1.5 border-t border-border pt-2.5 text-xs">
                        {shipment.tracking_events.map((ev) => (
                          <li
                            key={ev.id}
                            className="flex flex-wrap items-center justify-between gap-2 text-muted-foreground"
                          >
                            <span>
                              <Badge variant="secondary" className="mr-1.5">
                                {ev.status}
                              </Badge>
                              {ev.description}
                              {ev.location ? ` (${ev.location})` : ""}
                            </span>
                            <span>{formatDateTime(ev.event_timestamp)}</span>
                          </li>
                        ))}
                      </ul>
                    ) : null}
                  </div>
                ))}
              </div>
            )}

            {canManageShipping &&
            order.status !== "cancelled" &&
            order.status !== "delivered" &&
            order.fulfillment_status !== "fulfilled" ? (
              <form
                onSubmit={handleCreateShipment}
                className="flex flex-wrap items-end gap-3 border-t border-border pt-4"
              >
                <div className="space-y-1">
                  <Label htmlFor="new-ship-carrier">Carrier code</Label>
                  <Input
                    id="new-ship-carrier"
                    value={carrierCode}
                    onChange={(e) => setCarrierCode(e.target.value)}
                    placeholder="sandbox"
                    className="w-40"
                  />
                </div>
                <Button type="submit" size="sm" disabled={createShipment.isPending}>
                  <Truck className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>
                    {createShipment.isPending ? "Creating..." : "Create Shipment"}
                  </span>
                </Button>
              </form>
            ) : null}
          </>
        )}
      </CardContent>

      <ConfirmDialog
        open={Boolean(cancelTarget)}
        onOpenChange={(open) => {
          if (!open) setCancelTarget(null);
        }}
        title="Cancel shipment"
        description={
          cancelTarget
            ? `Are you sure you want to cancel shipment ${cancelTarget.shipment_number}?`
            : ""
        }
        confirmLabel="Cancel Shipment"
        isPending={cancelShipment.isPending}
        onConfirm={handleConfirmCancel}
      />
    </Card>
  );
}
