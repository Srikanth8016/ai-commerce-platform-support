import * as React from "react";
import { Info, Settings, ShieldAlert } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { useAuth } from "@/features/auth/hooks/use-auth";

export function OperationalSettingsCard(): React.JSX.Element {
  const { user, hasPermission } = useAuth();
  const isAdminAuthorized =
    (user?.roles.includes("admin") ?? false) ||
    hasPermission("admin:dashboard:read");

  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Settings className="h-4 w-4 text-accent" aria-hidden="true" />
            <CardTitle className="text-base">Agent Operational Settings</CardTitle>
          </div>
          <Badge variant="secondary">Read-Only</Badge>
        </div>
        <CardDescription>
          Runtime configuration governance for timeouts, retries, model selection,
          and feature flags.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {!isAdminAuthorized ? (
          <div className="flex items-start gap-2.5 rounded-lg border border-amber-200 bg-amber-50/40 p-4 text-xs text-foreground">
            <ShieldAlert
              className="mt-0.5 h-4 w-4 shrink-0 text-warning"
              aria-hidden="true"
            />
            <span>
              Operational settings are restricted to users with{" "}
              <code className="rounded bg-muted px-1">admin:dashboard:read</code>{" "}
              permission or <code className="rounded bg-muted px-1">admin</code>{" "}
              role.
            </span>
          </div>
        ) : (
          <div className="flex items-start gap-2.5 rounded-lg border border-dashed border-border bg-muted/20 p-4 text-xs text-muted-foreground">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
            <div className="space-y-1">
              <p className="font-medium text-foreground">
                Backend operational settings API is not yet exposed
              </p>
              <p>
                No <code className="rounded bg-muted px-1">/api/v1/admin/ai/settings</code>{" "}
                endpoint exists for modifying execution timeouts, retry counts,
                rate limits, or feature flags. Editable controls are intentionally
                omitted until backed by a real API.
              </p>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
