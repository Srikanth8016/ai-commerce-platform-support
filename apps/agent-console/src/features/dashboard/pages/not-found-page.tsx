import * as React from "react";
import { Link } from "react-router-dom";

import { Button } from "@/components/ui/button";

export function NotFoundPage(): React.JSX.Element {
  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-border bg-card py-16 text-center">
      <h1 className="text-2xl font-bold text-foreground">Page Not Found</h1>
      <p className="mt-2 text-sm text-muted-foreground">
        The requested console route does not exist or is scheduled for a future phase.
      </p>
      <Button asChild className="mt-6">
        <Link to="/">Back to Overview</Link>
      </Button>
    </div>
  );
}
