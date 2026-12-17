import * as React from "react";
import { useForm } from "react-hook-form";
import { useNavigate } from "react-router-dom";
import { zodResolver } from "@hookform/resolvers/zod";
import { Loader2, LogOut } from "lucide-react";
import { toast } from "sonner";

import { FormField } from "@/components/common/form-field";
import { Badge } from "@/components/ui/badge";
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
import { Input } from "@/components/ui/input";
import { updateMeRequest } from "@/features/auth/api/auth.api";
import { useAuth } from "@/features/auth/hooks/use-auth";
import {
  type UpdateProfileFormValues,
  updateProfileSchema,
} from "@/features/auth/schemas/auth.schemas";
import { extractApiError } from "@/lib/api-client";
import { formatDate } from "@/lib/utils";

export function ProfilePage(): React.JSX.Element {
  const { user, refreshProfile, logoutAll } = useAuth();
  const navigate = useNavigate();
  const [serverError, setServerError] = React.useState<string | null>(null);
  const [revokingAll, setRevokingAll] = React.useState(false);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting, isDirty },
  } = useForm<UpdateProfileFormValues>({
    resolver: zodResolver(updateProfileSchema),
    defaultValues: {
      first_name: user?.first_name ?? "",
      last_name: user?.last_name ?? "",
      phone_number: user?.phone_number ?? "",
    },
  });

  React.useEffect(() => {
    if (user) {
      reset({
        first_name: user.first_name,
        last_name: user.last_name,
        phone_number: user.phone_number ?? "",
      });
    }
  }, [user, reset]);

  if (!user) {
    return <></>;
  }

  const onSubmit = async (values: UpdateProfileFormValues): Promise<void> => {
    setServerError(null);
    try {
      const updated = await updateMeRequest({
        first_name: values.first_name.trim(),
        last_name: values.last_name.trim(),
        phone_number: values.phone_number?.trim() ? values.phone_number.trim() : null,
      });
      await refreshProfile();
      reset({
        first_name: updated.first_name,
        last_name: updated.last_name,
        phone_number: updated.phone_number ?? "",
      });
      toast.success("Profile updated.");
    } catch (error) {
      const detail = extractApiError(error);
      setServerError(detail.message);
      toast.error(detail.message);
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
    <div className="mx-auto max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-foreground">Customer Profile</h1>
        <p className="text-sm text-muted-foreground">
          View and update your personal details from your authenticated account.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Personal Information</CardTitle>
          <CardDescription>
            Email: {user.email} · Joined {formatDate(user.created_at)}
          </CardDescription>
        </CardHeader>
        <form onSubmit={(e) => void handleSubmit(onSubmit)(e)} noValidate>
          <CardContent className="space-y-4">
            {serverError ? (
              <div
                role="alert"
                className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-destructive"
              >
                {serverError}
              </div>
            ) : null}

            <div className="flex flex-wrap gap-2">
              <Badge variant={user.is_active ? "success" : "destructive"}>
                {user.is_active ? "Active" : "Inactive"}
              </Badge>
              <Badge variant={user.is_verified ? "success" : "warning"}>
                {user.is_verified ? "Email verified" : "Verification pending"}
              </Badge>
              {user.roles.map((role) => (
                <Badge key={role} variant="secondary">
                  {role}
                </Badge>
              ))}
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <FormField
                id="profile-first-name"
                label="First name"
                error={errors.first_name?.message}
              >
                <Input
                  id="profile-first-name"
                  aria-invalid={Boolean(errors.first_name)}
                  {...register("first_name")}
                />
              </FormField>

              <FormField
                id="profile-last-name"
                label="Last name"
                error={errors.last_name?.message}
              >
                <Input
                  id="profile-last-name"
                  aria-invalid={Boolean(errors.last_name)}
                  {...register("last_name")}
                />
              </FormField>
            </div>

            <FormField
              id="profile-phone"
              label="Phone number"
              error={errors.phone_number?.message}
            >
              <Input
                id="profile-phone"
                type="tel"
                placeholder="+14155550199"
                aria-invalid={Boolean(errors.phone_number)}
                {...register("phone_number")}
              />
            </FormField>
          </CardContent>
          <CardFooter className="justify-between">
            <Button type="submit" disabled={isSubmitting || !isDirty}>
              {isSubmitting ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  <span>Saving...</span>
                </>
              ) : (
                "Save changes"
              )}
            </Button>
          </CardFooter>
        </form>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-lg">Session Security</CardTitle>
          <CardDescription>
            Revoke all refresh tokens across every browser and device.
          </CardDescription>
        </CardHeader>
        <CardFooter>
          <Dialog>
            <DialogTrigger asChild>
              <Button variant="destructive" size="sm">
                <LogOut className="h-4 w-4" />
                <span>Sign out all devices</span>
              </Button>
            </DialogTrigger>
            <DialogContent>
              <DialogTitle>Sign out from all devices?</DialogTitle>
              <DialogDescription>
                This will revoke all active refresh tokens for your account and sign you out of
                this browser.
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
    </div>
  );
}
