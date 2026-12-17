import * as React from "react";
import { useForm } from "react-hook-form";
import { useLocation, useNavigate } from "react-router-dom";
import { zodResolver } from "@hookform/resolvers/zod";
import { Eye, EyeOff, Loader2, ShieldCheck } from "lucide-react";
import { toast } from "sonner";

import { FormField } from "@/components/common/form-field";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useAuth } from "@/features/auth/hooks/use-auth";
import {
  type AdminLoginFormValues,
  adminLoginSchema,
} from "@/features/auth/schemas/auth.schemas";
import { extractApiError } from "@/lib/api-client";

interface LocationState {
  from?: { pathname: string; search?: string };
}

const appTitle =
  (import.meta.env.VITE_ADMIN_APP_NAME as string | undefined) || "AI Commerce Admin";

export function AdminLoginPage(): React.JSX.Element {
  const { login, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [showPassword, setShowPassword] = React.useState(false);
  const [serverError, setServerError] = React.useState<string | null>(null);

  const state = location.state as LocationState | null;
  const fromPath = state?.from?.pathname;
  const safeDestination =
    fromPath && fromPath !== "/login" ? `${fromPath}${state?.from?.search ?? ""}` : "/";

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<AdminLoginFormValues>({
    resolver: zodResolver(adminLoginSchema),
    defaultValues: { email: "", password: "" },
  });

  const onSubmit = async (values: AdminLoginFormValues): Promise<void> => {
    setServerError(null);
    try {
      const profile = await login(values);
      const isAdmin =
        profile.roles.includes("admin") ||
        profile.permissions.includes("admin:dashboard:read");

      if (!isAdmin) {
        await logout();
        const msg = "Access denied. This portal is restricted to administrator accounts.";
        setServerError(msg);
        toast.error(msg);
        return;
      }

      toast.success(`Signed in as ${profile.first_name}.`);
      navigate(safeDestination, { replace: true });
    } catch (error) {
      const detail = extractApiError(error);
      setServerError(detail.message);
      toast.error(detail.message);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-background px-4 py-12">
      <div className="w-full max-w-md space-y-6">
        <div className="flex flex-col items-center space-y-2 text-center">
          <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-primary text-primary-foreground shadow-xs">
            <ShieldCheck className="h-6 w-6" aria-hidden="true" />
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground">{appTitle}</h1>
          <p className="text-sm text-muted-foreground">
            Enterprise Operations &amp; Platform Administration
          </p>
        </div>

        <Card>
          <CardHeader>
            <CardTitle>Administrator Sign In</CardTitle>
            <CardDescription>
              Sign in with your administrator credentials to manage the platform.
            </CardDescription>
          </CardHeader>

          <form onSubmit={(e) => void handleSubmit(onSubmit)(e)} noValidate>
            <CardContent className="space-y-4">
              {serverError ? (
                <div
                  role="alert"
                  className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive"
                >
                  {serverError}
                </div>
              ) : null}

              <FormField id="admin-login-email" label="Email" error={errors.email?.message}>
                <Input
                  id="admin-login-email"
                  type="email"
                  autoComplete="email"
                  placeholder="admin@example.com"
                  aria-invalid={Boolean(errors.email)}
                  {...register("email")}
                />
              </FormField>

              <FormField
                id="admin-login-password"
                label="Password"
                error={errors.password?.message}
              >
                <div className="relative">
                  <Input
                    id="admin-login-password"
                    type={showPassword ? "text" : "password"}
                    autoComplete="current-password"
                    placeholder="Enter your password"
                    aria-invalid={Boolean(errors.password)}
                    className="pr-10"
                    {...register("password")}
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((prev) => !prev)}
                    aria-label={showPassword ? "Hide password" : "Show password"}
                    className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded p-1 text-muted-foreground hover:text-foreground"
                  >
                    {showPassword ? (
                      <EyeOff className="h-4 w-4" aria-hidden="true" />
                    ) : (
                      <Eye className="h-4 w-4" aria-hidden="true" />
                    )}
                  </button>
                </div>
              </FormField>
            </CardContent>

            <CardFooter>
              <Button type="submit" className="w-full" disabled={isSubmitting}>
                {isSubmitting ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                    <span>Signing in...</span>
                  </>
                ) : (
                  <span>Sign in to Admin Portal</span>
                )}
              </Button>
            </CardFooter>
          </form>
        </Card>
      </div>
    </div>
  );
}
