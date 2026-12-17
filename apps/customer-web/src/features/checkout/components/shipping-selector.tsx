import * as React from "react";
import { Truck } from "lucide-react";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { ShippingMethod } from "@/features/orders/types/order.types";
import { cn } from "@/lib/utils";

interface ShippingOption {
  value: ShippingMethod;
  label: string;
  description: string;
}

const SHIPPING_OPTIONS: ShippingOption[] = [
  {
    value: "standard",
    label: "Standard Shipping",
    description: "Backend-calculated standard delivery rate (free threshold may apply).",
  },
  {
    value: "express",
    label: "Express Shipping",
    description: "Priority expedited shipping calculated at order placement.",
  },
  {
    value: "pickup",
    label: "Store / Warehouse Pickup",
    description: "Collect your order directly with no carrier shipping fee.",
  },
];

interface ShippingSelectorProps {
  value: ShippingMethod;
  disabled?: boolean;
  onChange: (method: ShippingMethod) => void;
}

export function ShippingSelector({
  value,
  disabled = false,
  onChange,
}: ShippingSelectorProps): React.JSX.Element {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-lg">
          <Truck className="h-5 w-5 text-accent" aria-hidden="true" />
          <span>2. Shipping Method</span>
        </CardTitle>
        <CardDescription>
          Select how you would like your order delivered. Final shipping charges are calculated by the backend when placing your order.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        {SHIPPING_OPTIONS.map((option) => {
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
                name="shipping_method"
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
      </CardContent>
    </Card>
  );
}
