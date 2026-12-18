import * as React from "react";
import { useNavigate } from "react-router-dom";
import { AlertTriangle, KeyRound, LogOut, Shield, Trash2 } from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { useAuth } from "@/features/auth/hooks/use-auth";

export function AccountSettingsPage(): React.JSX.Element {
  const { user, logout, logoutAll } = useAuth();
  const navigate = useNavigate();
  const [signingOut, setSigningOut] = React.useState(false);
  const [revokingAll, setRevokingAll] = React.useState(false);

  const handleLogoutCurrent = async (): Promise<void> => {
    setSigningOut(true);
    try {
      await logout();
      toast.success("You have been signed out.");
      navigate("/login", { replace: true });
    } finally {
      setSigningOut(false);
    }
  };

  const handleLogoutAll = async (): Promise<void> => {
    setRevokingAll(true);
    try {
      await logoutAll();
      toast.success("All active sessions have been signed out.");
      navigate("/login", { replace: true });
    } finally {
      setRevokingAll(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="border-b border-border pb-5">
        <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
          Account Settings &amp; Security
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Manage your active sessions and security preferences for {user?.email}.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-lg">
            <Shield className="h-5 w-5 text-accent" aria-hidden="true" />
            <span>Session Management</span>
          </CardTitle>
          <CardDescription>
            Sign out of this browser or revoke all active refresh tokens across every device.
          </CardDescription>
        </CardHeader>
        <CardFooter className="flex flex-wrap gap-3">
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={signingOut || revokingAll}
            onClick={() => void handleLogoutCurrent()}
          >
            <LogOut className="h-4 w-4" aria-hidden="true" />
            <span>{signingOut ? "Signing out..." : "Sign out current session"}</span>
          </Button>

          <Dialog>
            <DialogTrigger asChild>
              <Button
                type="button"
                variant="destructive"
                size="sm"
                disabled={signingOut || revokingAll}
              >
                <LogOut className="h-4 w-4" aria-hidden="true" />
                <span>Sign out all devices</span>
              </Button>
            </DialogTrigger>
            <DialogContent>
              <DialogTitle>Sign out from all devices?</DialogTitle>
              <DialogDescription>
                This will revoke all active refresh tokens for your account and sign you out of this browser.
              </DialogDescription>
              <div className="mt-6 flex justify-end gap-2">
                <DialogClose asChild>
                  <Button variant="outline" size="sm">
                    Cancel
                  </Button>
                </DialogClose>
                <Button
                  variant="destructive"
                  size="sm"
                  disabled={revokingAll}
                  onClick={() => void handleLogoutAll()}
                >
                  {revokingAll ? "Revoking..." : "Confirm sign out"}
                </Button>
              </div>
            </DialogContent>
          </Dialog>
        </CardFooter>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-lg">
            <KeyRound className="h-5 w-5 text-accent" aria-hidden="true" />
            <span>Password Management</span>
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div
            role="status"
            className="flex items-start gap-3 rounded-lg border border-amber-200 bg-amber-50 p-3.5 text-xs text-foreground"
          >
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-warning" aria-hidden="true" />
            <span>
              In-session password change is not yet exposed by the backend authentication API.
            </span>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-lg">
            <Trash2 className="h-5 w-5 text-muted-foreground" aria-hidden="true" />
            <span>Account Deletion</span>
          </CardTitle>
        </CardHeader>
        <CardContent>
          <p className="text-sm text-muted-foreground">
            Self-service account deletion is not supported by the backend API.
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
