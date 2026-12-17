import * as React from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  Info,
  LifeBuoy,
  MessageSquareText,
  RotateCcw,
  ShieldCheck,
  ShoppingCart,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { useAuth } from "@/features/auth/hooks/use-auth";

const MISSING_SUPPORT_ENDPOINTS = [
  "GET /api/v1/admin/support/tickets/summary — Support overview KPI counts & distributions",
  "GET /api/v1/admin/support/tickets — Paginated ticket queue with search, status, priority, category & agent filters",
  "GET /api/v1/admin/support/tickets/{ticket_id} — Ticket details, conversation history & timeline",
  "POST /api/v1/admin/support/tickets/{ticket_id}/messages — Customer replies & internal staff notes",
  "PATCH /api/v1/admin/support/tickets/{ticket_id} — Status, priority & assignment updates",
  "POST /api/v1/admin/support/tickets/{ticket_id}/escalate — Escalation workflow",
  "GET /api/v1/admin/users?role=support_agent — Available support agents list",
];

export function SupportTicketsPage(): React.JSX.Element {
  const { hasPermission } = useAuth();
  const canRespond = hasPermission("support:ticket:respond");
  const canReadOrders = hasPermission("orders:read");
  const canReadReturns = hasPermission("returns:read");
  const canReadReviews = hasPermission("reviews:read");

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 border-b border-border pb-6 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
            Support Tickets
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Customer support queue, ticket assignment, internal notes, and escalations.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Badge variant="secondary">Backend Module Pending</Badge>
          <Badge variant={canRespond ? "success" : "secondary"}>
            {canRespond ? "Respond Permission Active" : "Read-Only Access"}
          </Badge>
        </div>
      </div>

      <Card className="border-amber-200 bg-amber-50/40">
        <CardHeader>
          <div className="flex items-center gap-2">
            <AlertTriangle className="h-5 w-5 text-warning" aria-hidden="true" />
            <CardTitle className="text-base">
              Support Ticket Backend APIs Not Yet Implemented
            </CardTitle>
          </div>
          <CardDescription>
            The backend <code className="rounded bg-muted px-1">/api/v1</code> router
            currently does not expose support ticket, agent assignment, or ticket
            escalation endpoints. Placeholder metrics and simulated tickets are
            intentionally omitted.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3 text-xs text-muted-foreground">
          <p className="font-medium text-foreground">
            Required backend contracts to activate this module:
          </p>
          <ul className="list-disc space-y-1 pl-5">
            {MISSING_SUPPORT_ENDPOINTS.map((endpoint) => (
              <li key={endpoint} className="font-mono">
                {endpoint}
              </li>
            ))}
          </ul>
        </CardContent>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-accent" aria-hidden="true" />
              <CardTitle className="text-base">RBAC Permission Readiness</CardTitle>
            </div>
            <CardDescription>
              Evaluated from your authenticated backend user profile
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-2.5 text-sm">
            <div className="flex items-center justify-between">
              <span className="font-mono text-xs">support:ticket:read</span>
              <Badge variant="success">Granted</Badge>
            </div>
            <div className="flex items-center justify-between">
              <span className="font-mono text-xs">support:ticket:respond</span>
              <Badge variant={canRespond ? "success" : "secondary"}>
                {canRespond ? "Granted" : "Not Granted"}
              </Badge>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <LifeBuoy className="h-4 w-4 text-accent" aria-hidden="true" />
              <CardTitle className="text-base">Available Operational Tools</CardTitle>
            </div>
            <CardDescription>
              Live customer-support workflows currently backed by the API
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-2">
            {canReadOrders ? (
              <Button asChild variant="outline" size="sm">
                <Link to="/orders">
                  <ShoppingCart className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Orders</span>
                </Link>
              </Button>
            ) : null}
            {canReadReturns ? (
              <Button asChild variant="outline" size="sm">
                <Link to="/returns">
                  <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Returns</span>
                </Link>
              </Button>
            ) : null}
            {canReadReviews ? (
              <Button asChild variant="outline" size="sm">
                <Link to="/reviews">
                  <MessageSquareText className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Reviews</span>
                </Link>
              </Button>
            ) : null}
            {!canReadOrders && !canReadReturns && !canReadReviews ? (
              <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
                <Info className="h-3.5 w-3.5" aria-hidden="true" />
                <span>No additional support-related module permissions assigned.</span>
              </p>
            ) : null}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
