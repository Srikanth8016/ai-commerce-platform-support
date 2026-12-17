import * as React from "react";
import { Navigate, Outlet, useLocation } from "react-router-dom";

import { PageLoader } from "@/components/feedback/states";
import { useAuth } from "@/features/auth/hooks/use-auth";

interface LocationState {
  from?: {
    pathname: string;
    search?: string;
  };
}

export function ProtectedRoute(): React.JSX.Element {
  const { isAuthenticated, isLoading } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return <PageLoader label="Verifying session..." />;
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace state={{ from: location }} />;
  }

  return <Outlet />;
}

export function GuestOnlyRoute(): React.JSX.Element {
  const { isAuthenticated, isLoading } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return <PageLoader label="Loading..." />;
  }

  if (isAuthenticated) {
    const state = location.state as LocationState | null;
    const target = state?.from?.pathname
      ? `${state.from.pathname}${state.from.search ?? ""}`
      : "/account";
    return <Navigate to={target} replace />;
  }

  return <Outlet />;
}
