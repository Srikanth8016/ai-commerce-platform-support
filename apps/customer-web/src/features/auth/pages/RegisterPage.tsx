import * as React from "react";
import { useForm } from "react-hook-form";
import { Link, useNavigate } from "react-router-dom";
import { zodResolver } from "@hookform/resolvers/zod";
import { CheckCircle2, Circle, Eye, EyeOff, Loader2 } from "lucide-react";
import { toast } from "sonner";

import { FormField } from "@/components/common/form-field";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useAuth } from "@/features/auth/hooks/use-auth";
import { type RegisterFormValues, registerSchema } from "@/features/auth/schemas/auth.schemas";
import { extractApiError } from "@/lib/api-client";

export function RegisterPage(): React.JSX.Element {
  const { register: registerCustomer } = useAuth();
  const navigate = useNavigate();
  const [showPassword, setShowPassword] = React.useState(false);
  const [serverError, setServerError] = React.useState<string | null>(null);

  const {
    register,
    watch,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<RegisterFormValues>({
    resolver: zodResolver(registerSchema),
    defaultValues: {
      first_name: "",
      last_name: "",
      email: "",
      phone_number: "",
      password: "",
      confirm_password: "",
    },
  });

  const watchedPassword = watch("password") ?? "";
  const passwordChecks = [
    { label: "At least 10 characters", met: watchedPassword.length >= 10 },
    { label: "One uppercase letter", met: /[A-Z]/.test(watchedPassword) },
    { label: "One lowercase letter", met: /[a-z]/.test(watchedPassword) },
    { label: "One digit", met: /\d/.test(watchedPassword) },
    { label: "One special character", met: /[^A-Za-z0-9\s]/.test(watchedPassword) },
  ];

  const onSubmit = async (values: RegisterFormValues): Promise<void> => {
    setServerError(null);
    try {
      await registerCustomer({
        first_name: values.first_name.trim(),
        last_name: values.last_name.trim(),
        email: values.email.trim(),
        phone_number: values.phone_number?.trim() ? values.phone_number.trim() : null,
        password: values.password,
      });
      toast.success("Account created! Please sign in.");
      navigate("/login", { replace: true });
    } catch (error) {
      const detail = extractApiError(error);
      if (detail.fieldErrors) {
        for (const [field, msg] of Object.entries(detail.fieldErrors)) {
          if (field in values) {
            setError(field as keyof RegisterFormValues, { message: msg });
          }
        }
      }
      setServerError(detail.message);
      toast.error(detail.message);
    }
  };

  return (
    <div className="mx-auto flex max-w-lg flex-col justify-center py-6">
      <Card>
        <CardHeader>
          <CardTitle>Create your customer account</CardTitle>
          <CardDescription>
            Register to manage your profile and upcoming orders.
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

            <div className="grid gap-4 sm:grid-cols-2">
              <FormField
                id="reg-first-name"
                label="First name"
                error={errors.first_name?.message}
              >
                <Input
                  id="reg-first-name"
                  autoComplete="given-name"
                  placeholder="Asha"
                  aria-invalid={Boolean(errors.first_name)}
                  {...register("first_name")}
                />
              </FormField>

              <FormField
                id="reg-last-name"
                label="Last name"
                error={errors.last_name?.message}
              >
                <Input
                  id="reg-last-name"
                  autoComplete="family-name"
                  placeholder="Patel"
                  aria-invalid={Boolean(errors.last_name)}
                  {...register("last_name")}
                />
              </FormField>
            </div>

            <FormField id="reg-email" label="Email" error={errors.email?.message}>
              <Input
                id="reg-email"
                type="email"
                autoComplete="email"
                placeholder="asha@example.com"
                aria-invalid={Boolean(errors.email)}
                {...register("email")}
              />
            </FormField>

            <FormField
              id="reg-phone"
              label="Phone number (optional)"
              error={errors.phone_number?.message}
            >
              <Input
                id="reg-phone"
                type="tel"
                autoComplete="tel"
                placeholder="+14155550199"
                aria-invalid={Boolean(errors.phone_number)}
                {...register("phone_number")}
              />
            </FormField>

            <FormField id="reg-password" label="Password" error={errors.password?.message}>
              <div className="relative">
                <Input
                  id="reg-password"
                  type={showPassword ? "text" : "password"}
                  autoComplete="new-password"
                  placeholder="Create a strong password"
                  className="pr-10"
                  aria-invalid={Boolean(errors.password)}
                  {...register("password")}
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label={showPassword ? "Hide password" : "Show password"}
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded p-1 text-muted-foreground hover:text-foreground"
                >
                  {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
              <ul className="mt-2 grid grid-cols-1 gap-1 text-xs sm:grid-cols-2">
                {passwordChecks.map((check) => (
                  <li
                    key={check.label}
                    className={
                      check.met
                        ? "flex items-center gap-1.5 text-success"
                        : "flex items-center gap-1.5 text-muted-foreground"
                    }
                  >
                    {check.met ? (
                      <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                    ) : (
                      <Circle className="h-3.5 w-3.5" aria-hidden="true" />
                    )}
                    <span>{check.label}</span>
                  </li>
                ))}
              </ul>
            </FormField>

            <FormField
              id="reg-confirm-password"
              label="Confirm password"
              error={errors.confirm_password?.message}
            >
              <Input
                id="reg-confirm-password"
                type={showPassword ? "text" : "password"}
                autoComplete="new-password"
                placeholder="Re-enter your password"
                aria-invalid={Boolean(errors.confirm_password)}
                {...register("confirm_password")}
              />
            </FormField>
          </CardContent>

          <CardFooter className="flex flex-col gap-3">
            <Button type="submit" className="w-full" disabled={isSubmitting}>
              {isSubmitting ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  <span>Creating account...</span>
                </>
              ) : (
                "Create account"
              )}
            </Button>
            <p className="text-center text-sm text-muted-foreground">
              Already have an account?{" "}
              <Link to="/login" className="font-medium text-accent hover:underline">
                Sign in
              </Link>
            </p>
          </CardFooter>
        </form>
      </Card>
    </div>
  );
}
