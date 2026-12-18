import * as React from "react";
import { Navigate, Outlet, useLocation } from "react-router-dom";
import { LogOut, ShieldAlert } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/features/auth/hooks/use-auth";
import type { PermissionName } from "@/features/auth/types/auth.types";

function ConsoleLoadingScreen(): React.JSX.Element {
  return (
    <div className="flex min-h-screen items-center justify-center bg-background p-6">
      <div className="w-full max-w-md space-y-4">
        <Skeleton className="h-8 w-48" />
        <Skeleton className="h-32 w-full rounded-xl" />
      </div>
    </div>
  );
}

export function ConsoleProtectedRoute({
  requiredPermission,
}: {
  requiredPermission?: PermissionName;
}): React.JSX.Element {
  const { user, isAuthenticated, isConsoleAuthorized, isLoading, hasPermission, logout } =
    useAuth();
  const location = useLocation();

  if (isLoading) {
    return <ConsoleLoadingScreen />;
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" state={{ from: location.pathname }} replace />;
  }

  if (
    !isConsoleAuthorized ||
    (requiredPermission && !hasPermission(requiredPermission))
  ) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background p-6">
        <Card className="w-full max-w-md border-destructive/30">
          <CardHeader>
            <div className="flex items-center gap-2 text-destructive">
              <ShieldAlert className="h-5 w-5" aria-hidden="true" />
              <CardTitle className="text-lg">403 — Access Forbidden</CardTitle>
            </div>
            <p className="text-sm text-muted-foreground">
              Your account ({user?.email}) does not have permission to access the
              Agentic AI Console.
            </p>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            Current roles: {user?.roles.join(", ") || "none"}. Sign in with an
            authorized administrator or support supervisor account.
          </CardContent>
          <CardFooter>
            <Button
              type="button"
              variant="outline"
              className="w-full"
              onClick={() => void logout()}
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
  const { isAuthenticated, isConsoleAuthorized, isLoading } = useAuth();

  if (isLoading) {
    return <ConsoleLoadingScreen />;
  }

  if (isAuthenticated && isConsoleAuthorized) {
    return <Navigate to="/" replace />;
  }

  return <Outlet />;
}
