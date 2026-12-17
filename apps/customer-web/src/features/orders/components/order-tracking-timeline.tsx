import * as React from "react";
import { CheckCircle2, Clock, MapPin } from "lucide-react";

import { ShipmentStatusBadge } from "@/features/orders/components/order-status-badge";
import type { CustomerShipment } from "@/features/orders/types/order.types";
import { formatDate } from "@/lib/utils";

interface OrderTrackingTimelineProps {
  shipment: CustomerShipment;
}

function formatTimestamp(value: string): string {
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) {
    return value;
  }
  return parsed.toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function OrderTrackingTimeline({
  shipment,
}: OrderTrackingTimelineProps): React.JSX.Element {
  const sortedEvents = [...shipment.tracking_events].sort(
    (a, b) =>
      new Date(a.event_timestamp).getTime() - new Date(b.event_timestamp).getTime(),
  );

  if (sortedEvents.length === 0) {
    return (
      <div className="rounded-xl border border-border bg-muted/40 p-4 text-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Clock className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
            <span className="font-medium text-foreground">Current shipment status:</span>
          </div>
          <ShipmentStatusBadge status={shipment.status} />
        </div>
        <p className="mt-2 text-xs text-muted-foreground">
          Detailed carrier tracking events have not been recorded yet. Created on{" "}
          {formatDate(shipment.created_at)}.
        </p>
      </div>
    );
  }

  return (
    <ol
      aria-label={`Tracking timeline for shipment ${shipment.shipment_number}`}
      className="relative space-y-5 border-l-2 border-border pl-6"
    >
      {sortedEvents.map((event, index) => {
        const isLatest = index === sortedEvents.length - 1;
        return (
          <li key={event.id} className="relative">
            <span
              aria-hidden="true"
              className="absolute -left-[31px] top-0.5 flex h-5 w-5 items-center justify-center rounded-full bg-card ring-2 ring-border"
            >
              <CheckCircle2
                className={
                  isLatest ? "h-4 w-4 text-accent" : "h-3.5 w-3.5 text-muted-foreground"
                }
              />
            </span>

            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <ShipmentStatusBadge status={event.status} />
                <time
                  dateTime={event.event_timestamp}
                  className="text-xs text-muted-foreground"
                >
                  {formatTimestamp(event.event_timestamp)}
                </time>
              </div>
              <p className="text-sm font-medium text-foreground">{event.description}</p>
              {event.location ? (
                <p className="inline-flex items-center gap-1 text-xs text-muted-foreground">
                  <MapPin className="h-3 w-3" aria-hidden="true" />
                  <span>{event.location}</span>
                </p>
              ) : null}
            </div>
          </li>
        );
      })}
    </ol>
  );
}
