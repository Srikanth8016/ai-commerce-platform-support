import * as React from "react";
import { Link } from "react-router-dom";
import { Package, Shield, UserCheck } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuth } from "@/features/auth/hooks/use-auth";
import { formatDate } from "@/lib/utils";

export function AccountPage(): React.JSX.Element {
  const { user } = useAuth();

  if (!user) {
    return <></>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground">
            Account Overview
          </h1>
          <p className="text-sm text-muted-foreground">
            Signed in as {user.first_name} {user.last_name} ({user.email})
          </p>
        </div>
        <Button asChild>
          <Link to="/account/profile">Edit profile</Link>
        </Button>
      </div>

      <div className="grid gap-6 md:grid-cols-3">
        <Card>
          <CardHeader>
            <UserCheck className="h-5 w-5 text-accent" aria-hidden="true" />
            <CardTitle className="pt-1 text-base">Account Status</CardTitle>
            <CardDescription>Member since {formatDate(user.created_at)}</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-2">
            <Badge variant={user.is_active ? "success" : "destructive"}>
              {user.is_active ? "Active" : "Inactive"}
            </Badge>
            <Badge variant={user.is_verified ? "success" : "warning"}>
              {user.is_verified ? "Verified" : "Unverified"}
            </Badge>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <Shield className="h-5 w-5 text-accent" aria-hidden="true" />
            <CardTitle className="pt-1 text-base">Security &amp; Sessions</CardTitle>
            <CardDescription>Manage your profile and active refresh sessions.</CardDescription>
          </CardHeader>
          <CardContent>
            <Button asChild variant="outline" size="sm">
              <Link to="/account/profile">Profile &amp; sessions</Link>
            </Button>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <Package className="h-5 w-5 text-accent" aria-hidden="true" />
            <CardTitle className="pt-1 text-base">Orders &amp; Tracking</CardTitle>
            <CardDescription>
              View your order history, shipment tracking timelines, and order details.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-2">
            <Button asChild variant="outline" size="sm">
              <Link to="/account/orders">View order history</Link>
            </Button>
            <Button asChild variant="ghost" size="sm">
              <Link to="/account/returns">Returns &amp; refunds</Link>
            </Button>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
