import { z } from "zod";

const COMMON_WEAK_SUBSTRINGS = ["password", "123456", "qwerty"];

export const passwordPolicySchema = z
  .string()
  .min(10, "Password must be at least 10 characters long.")
  .max(128, "Password must not exceed 128 characters.")
  .refine((val) => /[A-Z]/.test(val), "Password must include at least one uppercase letter.")
  .refine((val) => /[a-z]/.test(val), "Password must include at least one lowercase letter.")
  .refine((val) => /\d/.test(val), "Password must include at least one digit.")
  .refine(
    (val) => /[^A-Za-z0-9\s]/.test(val),
    "Password must include at least one special character.",
  )
  .refine(
    (val) => !COMMON_WEAK_SUBSTRINGS.some((sub) => val.toLowerCase().includes(sub)),
    "Password is too common or predictable.",
  );

export const loginSchema = z.object({
  email: z.string().trim().email("Please enter a valid email address."),
  password: z.string().min(1, "Password is required.").max(128),
});

export type LoginFormValues = z.infer<typeof loginSchema>;

export const registerSchema = z
  .object({
    first_name: z
      .string()
      .trim()
      .min(1, "First name is required.")
      .max(100, "First name must not exceed 100 characters."),
    last_name: z
      .string()
      .trim()
      .min(1, "Last name is required.")
      .max(100, "Last name must not exceed 100 characters."),
    email: z.string().trim().email("Please enter a valid email address."),
    phone_number: z
      .string()
      .trim()
      .max(32, "Phone number must not exceed 32 characters.")
      .optional()
      .or(z.literal("")),
    password: passwordPolicySchema,
    confirm_password: z.string().min(1, "Please confirm your password."),
  })
  .refine((data) => data.password === data.confirm_password, {
    message: "Passwords do not match.",
    path: ["confirm_password"],
  });

export type RegisterFormValues = z.infer<typeof registerSchema>;

export const forgotPasswordSchema = z.object({
  email: z.string().trim().email("Please enter a valid email address."),
});

export type ForgotPasswordFormValues = z.infer<typeof forgotPasswordSchema>;

export const resetPasswordSchema = z
  .object({
    token: z.string().trim().min(8, "Reset token is required."),
    password: passwordPolicySchema,
    confirm_password: z.string().min(1, "Please confirm your password."),
  })
  .refine((data) => data.password === data.confirm_password, {
    message: "Passwords do not match.",
    path: ["confirm_password"],
  });

export type ResetPasswordFormValues = z.infer<typeof resetPasswordSchema>;

export const updateProfileSchema = z.object({
  first_name: z.string().trim().min(1, "First name is required.").max(100),
  last_name: z.string().trim().min(1, "Last name is required.").max(100),
  phone_number: z
    .string()
    .trim()
    .max(32, "Phone number must not exceed 32 characters.")
    .optional()
    .or(z.literal("")),
});

export type UpdateProfileFormValues = z.infer<typeof updateProfileSchema>;
