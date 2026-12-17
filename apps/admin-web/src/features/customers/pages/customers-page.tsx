import * as React from "react";
import { useNavigate } from "react-router-dom";
import { Info, Search, Users } from "lucide-react";
import { z } from "zod";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

const uuidSchema = z
  .string()
  .trim()
  .uuid("Please enter a valid customer UUID (e.g., 550e8400-e29b-41d4-a716-446655440000)");

export function CustomersPage(): React.JSX.Element {
  const navigate = useNavigate();
  const [customerIdInput, setCustomerIdInput] = React.useState("");
  const [validationError, setValidationError] = React.useState<string | null>(null);

  const handleLookup = (event: React.FormEvent): void => {
    event.preventDefault();
    const parsed = uuidSchema.safeParse(customerIdInput);
    if (!parsed.success) {
      setValidationError(parsed.error.issues[0]?.message ?? "Invalid customer UUID.");
      return;
    }
    setValidationError(null);
    navigate(`/customers/${parsed.data}`);
  };

  return (
    <div className="space-y-6">
      <div className="border-b border-border pb-6">
        <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
          Customers
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Customer directory and cross-module operational context.
        </p>
      </div>

      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Search className="h-4 w-4 text-accent" aria-hidden="true" />
              <CardTitle className="text-base">Inspect Customer by User ID</CardTitle>
            </div>
            <Badge variant="success">Live Context</Badge>
          </div>
          <CardDescription>
            Look up a customer&apos;s orders, returns, and payment history using their UUID
            (also linked directly from any Order Details page).
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleLookup} className="space-y-3" noValidate>
            <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
              <div className="flex-1 space-y-1.5">
                <Label htmlFor="customer-uuid-input">Customer User ID (UUID)</Label>
                <Input
                  id="customer-uuid-input"
                  value={customerIdInput}
                  onChange={(e) => setCustomerIdInput(e.target.value)}
                  placeholder="550e8400-e29b-41d4-a716-446655440000"
                  aria-invalid={Boolean(validationError)}
                />
              </div>
              <Button type="submit">Open Customer Context</Button>
            </div>
            {validationError ? (
              <p className="text-xs text-destructive">{validationError}</p>
            ) : null}
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Users className="h-4 w-4 text-accent" aria-hidden="true" />
              <CardTitle className="text-base">Customer Directory</CardTitle>
            </div>
            <Badge variant="secondary">Endpoint Pending</Badge>
          </div>
          <CardDescription>
            Paginated customer listing, search, and account status management
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="flex items-start gap-3 rounded-lg border border-dashed border-border bg-muted/20 p-4 text-sm text-muted-foreground">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
            <div className="space-y-1">
              <p className="font-medium text-foreground">
                Admin customer directory endpoint not yet exposed by the backend
              </p>
              <p className="text-xs">
                The backend does not currently provide{" "}
                <code className="rounded bg-muted px-1 py-0.5">/api/v1/admin/users</code> or{" "}
                <code className="rounded bg-muted px-1 py-0.5">/api/v1/admin/customers</code>{" "}
                endpoints for listing, searching, or suspending customer accounts. Use the
                User ID lookup above or navigate from an order&apos;s Customer section to
                view real order, return, and payment context.
              </p>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
