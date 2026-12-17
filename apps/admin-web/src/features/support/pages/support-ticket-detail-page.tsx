import * as React from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, Info } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export function SupportTicketDetailPage(): React.JSX.Element {
  const { ticketId = "" } = useParams<{ ticketId: string }>();

  return (
    <div className="space-y-6">
      <div>
        <Button asChild variant="ghost" size="sm" className="-ml-2 mb-2">
          <Link to="/support">
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>Back to Support Tickets</span>
          </Link>
        </Button>
      </div>

      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="text-lg">Ticket {ticketId}</CardTitle>
              <CardDescription>
                Ticket details, conversation history, assignment, and escalation
              </CardDescription>
            </div>
            <Badge variant="secondary">Endpoint Pending</Badge>
          </div>
        </CardHeader>
        <CardContent>
          <div className="flex items-start gap-2.5 rounded-lg border border-dashed border-border bg-muted/20 p-4 text-sm text-muted-foreground">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
            <span>
              Support ticket detail, customer reply, internal note, assignment, and
              escalation endpoints are not yet exposed by the backend{" "}
              <code className="rounded bg-muted px-1 py-0.5">/api/v1</code> router.
            </span>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
