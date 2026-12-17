import { z } from "zod";

export const adminLoginSchema = z.object({
  email: z.string().trim().email("Please enter a valid email address."),
  password: z.string().min(1, "Password is required.").max(128),
});

export type AdminLoginFormValues = z.infer<typeof adminLoginSchema>;
