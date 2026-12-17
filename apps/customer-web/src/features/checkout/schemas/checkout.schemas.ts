import { z } from "zod";

export const addressSnapshotSchema = z.object({
  full_name: z
    .string()
    .trim()
    .min(2, "Full name must be at least 2 characters.")
    .max(150, "Full name cannot exceed 150 characters."),
  phone_number: z
    .string()
    .trim()
    .min(5, "Phone number must be at least 5 characters.")
    .max(32, "Phone number cannot exceed 32 characters."),
  line1: z
    .string()
    .trim()
    .min(2, "Street address is required.")
    .max(255, "Address line 1 cannot exceed 255 characters."),
  line2: z
    .string()
    .trim()
    .max(255, "Address line 2 cannot exceed 255 characters.")
    .optional(),
  city: z
    .string()
    .trim()
    .min(1, "City is required.")
    .max(120, "City cannot exceed 120 characters."),
  state: z
    .string()
    .trim()
    .min(1, "State or province is required.")
    .max(120, "State cannot exceed 120 characters."),
  postal_code: z
    .string()
    .trim()
    .min(2, "Postal code must be at least 2 characters.")
    .max(32, "Postal code cannot exceed 32 characters."),
  country: z
    .string()
    .trim()
    .length(2, "Use a 2-letter ISO country code (e.g. US).")
    .regex(/^[A-Za-z]{2}$/, "Country must be a 2-letter ISO code.")
    .transform((val) => val.toUpperCase()),
});

export type AddressFormValues = z.infer<typeof addressSnapshotSchema>;

export const checkoutFormSchema = z.object({
  shipping_address: addressSnapshotSchema,
  shipping_method: z.enum(["standard", "express", "pickup"]),
  payment_mode: z.enum(["card_sandbox", "pay_later"]),
  customer_notes: z
    .string()
    .trim()
    .max(1000, "Order notes cannot exceed 1000 characters.")
    .optional(),
});

export type CheckoutFormValues = z.infer<typeof checkoutFormSchema>;
