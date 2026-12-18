import * as React from "react";
import { useNavigate } from "react-router-dom";
import { KeyRound, LogOut, Shield, Trash2 } from "lucide-react";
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
import { changePasswordRequest, deleteAccountRequest } from "@/features/auth/api/auth.api";
import { useAuth } from "@/features/auth/hooks/use-auth";
import { extractApiError } from "@/lib/api-client";

export function AccountSettingsPage(): React.JSX.Element {
  const { user, logout, logoutAll } = useAuth();
  const navigate = useNavigate();
  const [signingOut, setSigningOut] = React.useState(false);
  const [revokingAll, setRevokingAll] = React.useState(false);

  const [currentPassword, setCurrentPassword] = React.useState("");
  const [newPassword, setNewPassword] = React.useState("");
  const [confirmPassword, setConfirmPassword] = React.useState("");
  const [passwordError, setPasswordError] = React.useState<string | null>(null);
  const [changingPassword, setChangingPassword] = React.useState(false);

  const [deletePassword, setDeletePassword] = React.useState("");
  const [deleteError, setDeleteError] = React.useState<string | null>(null);
  const [deletingAccount, setDeletingAccount] = React.useState(false);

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

  const handleChangePassword = async (event: React.FormEvent): Promise<void> => {
    event.preventDefault();
    setPasswordError(null);
    if (!currentPassword) {
      setPasswordError("Please enter your current password.");
      return;
    }
    if (newPassword.length < 10) {
      setPasswordError("New password must be at least 10 characters long.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setPasswordError("New password and confirmation do not match.");
      return;
    }

    setChangingPassword(true);
    try {
      await changePasswordRequest({
        current_password: currentPassword,
        new_password: newPassword,
      });
      toast.success("Password updated. Please sign in again with your new password.");
      await logout();
      navigate("/login", { replace: true });
    } catch (err) {
      setPasswordError(extractApiError(err).message);
    } finally {
      setChangingPassword(false);
    }
  };

  const handleDeleteAccount = async (): Promise<void> => {
    setDeleteError(null);
    if (!deletePassword) {
      setDeleteError("Please enter your password to confirm account deletion.");
      return;
    }
    setDeletingAccount(true);
    try {
      await deleteAccountRequest(deletePassword);
      toast.success("Your account has been deactivated and anonymized.");
      await logout();
      navigate("/login", { replace: true });
    } catch (err) {
      setDeleteError(extractApiError(err).message);
    } finally {
      setDeletingAccount(false);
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
          <CardDescription>
            Update your password. Changing your password revokes all existing sessions.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleChangePassword} className="space-y-4 max-w-md">
            {passwordError ? (
              <p role="alert" className="text-sm font-medium text-destructive">
                {passwordError}
              </p>
            ) : null}

            <label className="block space-y-1 text-sm">
              <span className="font-medium">Current Password</span>
              <input
                type="password"
                aria-label="Current Password"
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
                className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
              />
            </label>

            <label className="block space-y-1 text-sm">
              <span className="font-medium">New Password</span>
              <input
                type="password"
                aria-label="New Password"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
              />
            </label>

            <label className="block space-y-1 text-sm">
              <span className="font-medium">Confirm New Password</span>
              <input
                type="password"
                aria-label="Confirm New Password"
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
              />
            </label>

            <Button type="submit" size="sm" disabled={changingPassword}>
              {changingPassword ? "Updating..." : "Update Password"}
            </Button>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-lg">
            <Trash2 className="h-5 w-5 text-destructive" aria-hidden="true" />
            <span>Account Deletion</span>
          </CardTitle>
          <CardDescription>
            Permanently deactivate and anonymize your account. Order history is preserved for compliance.
          </CardDescription>
        </CardHeader>
        <CardFooter>
          <Dialog>
            <DialogTrigger asChild>
              <Button type="button" variant="destructive" size="sm">
                <Trash2 className="h-4 w-4" aria-hidden="true" />
                <span>Delete Account</span>
              </Button>
            </DialogTrigger>
            <DialogContent>
              <DialogTitle>Delete your account?</DialogTitle>
              <DialogDescription>
                This action deactivates your login and anonymizes your personal profile. Enter your password to confirm.
              </DialogDescription>
              <div className="mt-4 space-y-2">
                {deleteError ? (
                  <p role="alert" className="text-sm font-medium text-destructive">
                    {deleteError}
                  </p>
                ) : null}
                <label className="block space-y-1 text-sm">
                  <span className="font-medium">Confirm Password</span>
                  <input
                    type="password"
                    aria-label="Confirm account deletion password"
                    value={deletePassword}
                    onChange={(e) => setDeletePassword(e.target.value)}
                    className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                  />
                </label>
              </div>
              <div className="mt-6 flex justify-end gap-2">
                <DialogClose asChild>
                  <Button variant="outline" size="sm">
                    Cancel
                  </Button>
                </DialogClose>
                <Button
                  type="button"
                  variant="destructive"
                  size="sm"
                  disabled={deletingAccount}
                  onClick={() => void handleDeleteAccount()}
                >
                  {deletingAccount ? "Deleting..." : "Confirm Delete Account"}
                </Button>
              </div>
            </DialogContent>
          </Dialog>
        </CardFooter>
      </Card>
    </div>
  );
}
