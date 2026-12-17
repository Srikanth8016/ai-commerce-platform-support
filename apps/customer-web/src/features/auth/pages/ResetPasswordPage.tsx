import * as React from "react";
import { useForm } from "react-hook-form";
import { Link } from "react-router-dom";
import { zodResolver } from "@hookform/resolvers/zod";
import { Info } from "lucide-react";

import { FormField } from "@/components/common/form-field";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import {
  type ResetPasswordFormValues,
  resetPasswordSchema,
} from "@/features/auth/schemas/auth.schemas";

export function ResetPasswordPage(): React.JSX.Element {
  const [notice, setNotice] = React.useState<string | null>(null);
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<ResetPasswordFormValues>({
    resolver: zodResolver(resetPasswordSchema),
    defaultValues: { token: "", password: "", confirm_password: "" },
  });

  const onSubmit = (): void => {
    setNotice(
      "Password reset submission is pending backend endpoint implementation (/auth/reset-password).",
    );
  };

  return (
    <div className="mx-auto flex max-w-md flex-col justify-center py-8">
      <Card>
        <CardHeader>
          <CardTitle>Set a new password</CardTitle>
          <CardDescription>
            Provide your reset token and choose a new password.
          </CardDescription>
        </CardHeader>
        <form onSubmit={(e) => void handleSubmit(onSubmit)(e)} noValidate>
          <CardContent className="space-y-4">
            <div className="flex items-start gap-2.5 rounded-md border border-amber-200 bg-amber-50 p-3 text-xs text-warning">
              <Info className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>
                Backend password-reset API integration is pending. No password changes are
                performed until the backend endpoint is enabled.
              </span>
            </div>

            {notice ? (
              <div
                role="status"
                className="rounded-md border border-border bg-muted px-3 py-2 text-sm text-foreground"
              >
                {notice}
              </div>
            ) : null}

            <FormField id="reset-token" label="Reset token" error={errors.token?.message}>
              <Input
                id="reset-token"
                placeholder="Paste reset token"
                aria-invalid={Boolean(errors.token)}
                {...register("token")}
              />
            </FormField>

            <FormField id="reset-password" label="New password" error={errors.password?.message}>
              <Input
                id="reset-password"
                type="password"
                autoComplete="new-password"
                placeholder="Enter new password"
                aria-invalid={Boolean(errors.password)}
                {...register("password")}
              />
            </FormField>

            <FormField
              id="reset-confirm"
              label="Confirm new password"
              error={errors.confirm_password?.message}
            >
              <Input
                id="reset-confirm"
                type="password"
                autoComplete="new-password"
                placeholder="Confirm new password"
                aria-invalid={Boolean(errors.confirm_password)}
                {...register("confirm_password")}
              />
            </FormField>
          </CardContent>
          <CardFooter className="flex flex-col gap-3">
            <Button type="submit" className="w-full">
              Reset password
            </Button>
            <Link to="/login" className="text-sm font-medium text-accent hover:underline">
              Back to sign in
            </Link>
          </CardFooter>
        </form>
      </Card>
    </div>
  );
}
