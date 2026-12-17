import * as React from "react";
import { Navigate, Outlet, useLocation } from "react-router-dom";
import { LogOut, ShieldAlert } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/features/auth/hooks/use-auth";
import type { PermissionName } from "@/features/auth/types/auth.types";

interface AdminProtectedRouteProps {
  requiredPermission?: PermissionName;
}

export function AdminProtectedRoute({
  requiredPermission,
}: AdminProtectedRouteProps): React.JSX.Element {
  const { isAuthenticated, isAdmin, isLoading, user, hasPermission, logout } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return (
      <div className="mx-auto max-w-4xl space-y-4 p-8" aria-label="Restoring admin session">
        <Skeleton className="h-8 w-56" />
        <Skeleton className="h-40 w-full rounded-xl" />
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace state={{ from: location }} />;
  }

  const hasRequiredAccess =
    isAdmin && (!requiredPermission || hasPermission(requiredPermission));

  if (!hasRequiredAccess) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background px-4 py-12">
        <Card className="w-full max-w-md border-destructive/30">
          <CardHeader>
            <div className="flex items-center gap-2 text-destructive">
              <ShieldAlert className="h-5 w-5" aria-hidden="true" />
              <CardTitle className="text-lg">403 — Access Forbidden</CardTitle>
            </div>
            <CardDescription>
              Your account ({user?.email}) does not have administrator permissions to access the Admin Portal.
            </CardDescription>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            Current roles: {user?.roles.join(", ") || "none"}. Sign in with an administrator account to continue.
          </CardContent>
          <CardFooter>
            <Button
              type="button"
              variant="outline"
              onClick={() => void logout()}
              className="w-full"
            >
              <LogOut className="h-4 w-4" aria-hidden="true" />
              <span>Sign out and switch account</span>
            </Button>
          </CardFooter>
        </Card>
      </div>
    );
  }

  return <Outlet />;
}

export function GuestOnlyRoute(): React.JSX.Element {
  const { isAuthenticated, isAdmin, isLoading } = useAuth();

  if (isLoading) {
    return (
      <div className="mx-auto max-w-md space-y-4 p-8">
        <Skeleton className="h-8 w-40" />
        <Skeleton className="h-64 w-full rounded-xl" />
      </div>
    );
  }

  if (isAuthenticated && isAdmin) {
    return <Navigate to="/" replace />;
  }

  return <Outlet />;
}
