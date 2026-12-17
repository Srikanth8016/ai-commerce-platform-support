import * as React from "react";
import type { FieldErrors, UseFormRegister } from "react-hook-form";
import { MapPin } from "lucide-react";

import { FormField } from "@/components/common/form-field";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import type { CheckoutFormValues } from "@/features/checkout/schemas/checkout.schemas";

interface AddressSelectorProps {
  register: UseFormRegister<CheckoutFormValues>;
  errors: FieldErrors<CheckoutFormValues>["shipping_address"];
  disabled?: boolean;
}

export function AddressSelector({
  register,
  errors,
  disabled = false,
}: AddressSelectorProps): React.JSX.Element {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-lg">
          <MapPin className="h-5 w-5 text-accent" aria-hidden="true" />
          <span>1. Delivery Address</span>
        </CardTitle>
        <CardDescription>
          Enter the shipping address for this order. Stored address book selection is not yet available on the backend.
        </CardDescription>
      </CardHeader>

      <CardContent className="grid gap-4 sm:grid-cols-2">
        <FormField
          id="shipping-full-name"
          label="Full name"
          error={errors?.full_name?.message}
        >
          <Input
            id="shipping-full-name"
            type="text"
            autoComplete="name"
            disabled={disabled}
            aria-invalid={Boolean(errors?.full_name)}
            placeholder="Asha Patel"
            {...register("shipping_address.full_name")}
          />
        </FormField>

        <FormField
          id="shipping-phone"
          label="Phone number"
          error={errors?.phone_number?.message}
        >
          <Input
            id="shipping-phone"
            type="tel"
            autoComplete="tel"
            disabled={disabled}
            aria-invalid={Boolean(errors?.phone_number)}
            placeholder="+14155550199"
            {...register("shipping_address.phone_number")}
          />
        </FormField>

        <div className="sm:col-span-2">
          <FormField
            id="shipping-line1"
            label="Street address"
            error={errors?.line1?.message}
          >
            <Input
              id="shipping-line1"
              type="text"
              autoComplete="address-line1"
              disabled={disabled}
              aria-invalid={Boolean(errors?.line1)}
              placeholder="123 Market St"
              {...register("shipping_address.line1")}
            />
          </FormField>
        </div>

        <div className="sm:col-span-2">
          <FormField
            id="shipping-line2"
            label="Apartment, suite, etc. (optional)"
            error={errors?.line2?.message}
          >
            <Input
              id="shipping-line2"
              type="text"
              autoComplete="address-line2"
              disabled={disabled}
              aria-invalid={Boolean(errors?.line2)}
              placeholder="Apt 4B"
              {...register("shipping_address.line2")}
            />
          </FormField>
        </div>

        <FormField
          id="shipping-city"
          label="City"
          error={errors?.city?.message}
        >
          <Input
            id="shipping-city"
            type="text"
            autoComplete="address-level2"
            disabled={disabled}
            aria-invalid={Boolean(errors?.city)}
            placeholder="San Francisco"
            {...register("shipping_address.city")}
          />
        </FormField>

        <FormField
          id="shipping-state"
          label="State / Province"
          error={errors?.state?.message}
        >
          <Input
            id="shipping-state"
            type="text"
            autoComplete="address-level1"
            disabled={disabled}
            aria-invalid={Boolean(errors?.state)}
            placeholder="CA"
            {...register("shipping_address.state")}
          />
        </FormField>

        <FormField
          id="shipping-postal-code"
          label="Postal code"
          error={errors?.postal_code?.message}
        >
          <Input
            id="shipping-postal-code"
            type="text"
            autoComplete="postal-code"
            disabled={disabled}
            aria-invalid={Boolean(errors?.postal_code)}
            placeholder="94105"
            {...register("shipping_address.postal_code")}
          />
        </FormField>

        <FormField
          id="shipping-country"
          label="Country (2-letter ISO code)"
          hint="Example: US, CA, GB, IN"
          error={errors?.country?.message}
        >
          <Input
            id="shipping-country"
            type="text"
            maxLength={2}
            autoComplete="country"
            disabled={disabled}
            aria-invalid={Boolean(errors?.country)}
            placeholder="US"
            {...register("shipping_address.country")}
          />
        </FormField>
      </CardContent>
    </Card>
  );
}
