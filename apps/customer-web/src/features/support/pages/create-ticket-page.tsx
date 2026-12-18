import * as React from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, ArrowLeft } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export function CreateTicketPage(): React.JSX.Element {
  return (
    <div className="space-y-6">
      <div className="space-y-2 border-b border-border pb-5">
        <Link
          to="/account/support"
          className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          <span>Support Tickets</span>
        </Link>
        <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
          Create Support Ticket
        </h1>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-lg">
            <AlertTriangle className="h-5 w-5 text-warning" aria-hidden="true" />
            <span>Support Ticket Creation Unavailable</span>
          </CardTitle>
          <CardDescription>
            The backend support ticket API is not yet implemented, so new tickets cannot be submitted at this time.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Button variant="outline" size="sm" asChild>
            <Link to="/account/support">Return to Support</Link>
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}
