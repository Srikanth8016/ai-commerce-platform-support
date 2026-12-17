import * as React from "react";
import { CreditCard, ShieldCheck } from "lucide-react";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { cn } from "@/lib/utils";

export type CheckoutPaymentMode = "card_sandbox" | "pay_later";

interface PaymentMethodSelectorProps {
  value: CheckoutPaymentMode;
  disabled?: boolean;
  onChange: (mode: CheckoutPaymentMode) => void;
}

const PAYMENT_OPTIONS: Array<{
  value: CheckoutPaymentMode;
  label: string;
  description: string;
}> = [
  {
    value: "card_sandbox",
    label: "Pay Now (Sandbox Card Intent)",
    description:
      "Creates, authorizes, and captures a payment intent through the backend payment provider without storing card credentials.",
  },
  {
    value: "pay_later",
    label: "Place Order Now, Pay Later",
    description:
      "Creates your order in pending payment status so you can complete payment from the order confirmation page.",
  },
];

export function PaymentMethodSelector({
  value,
  disabled = false,
  onChange,
}: PaymentMethodSelectorProps): React.JSX.Element {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-lg">
          <CreditCard className="h-5 w-5 text-accent" aria-hidden="true" />
          <span>3. Payment Method</span>
        </CardTitle>
        <CardDescription>
          Choose how to process payment. No card numbers or sensitive credentials are collected or stored by this storefront.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        {PAYMENT_OPTIONS.map((option) => {
          const isSelected = value === option.value;
          return (
            <label
              key={option.value}
              className={cn(
                "flex cursor-pointer items-start gap-3 rounded-lg border p-3.5 transition-colors",
                isSelected
                  ? "border-accent bg-accent/5"
                  : "border-border bg-card hover:bg-muted/40",
                disabled && "cursor-not-allowed opacity-60",
              )}
            >
              <input
                type="radio"
                name="payment_mode"
                value={option.value}
                checked={isSelected}
                disabled={disabled}
                onChange={() => onChange(option.value)}
                className="mt-1 h-4 w-4 accent-accent"
              />
              <div className="space-y-0.5">
                <p className="text-sm font-semibold text-foreground">{option.label}</p>
                <p className="text-xs text-muted-foreground">{option.description}</p>
              </div>
            </label>
          );
        })}

        <div className="flex items-center gap-2 rounded-lg bg-muted/60 px-3 py-2 text-xs text-muted-foreground">
          <ShieldCheck className="h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
          <span>
            Order totals are verified and locked by the backend before any payment intent is created.
          </span>
        </div>
      </CardContent>
    </Card>
  );
}
