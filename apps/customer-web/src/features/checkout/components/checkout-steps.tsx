import * as React from "react";
import { Check } from "lucide-react";

import { cn } from "@/lib/utils";

const STEPS = [
  { id: 1, label: "Delivery Address" },
  { id: 2, label: "Shipping Method" },
  { id: 3, label: "Payment & Review" },
];

interface CheckoutStepsProps {
  currentStep?: number;
}

export function CheckoutSteps({ currentStep = 1 }: CheckoutStepsProps): React.JSX.Element {
  return (
    <nav aria-label="Checkout progress" className="rounded-xl border border-border bg-card p-4">
      <ol className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        {STEPS.map((step) => {
          const isCompleted = step.id < currentStep;
          const isCurrent = step.id === currentStep;
          return (
            <li key={step.id} className="flex items-center gap-3">
              <span
                className={cn(
                  "flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-xs font-semibold",
                  isCompleted
                    ? "bg-accent text-accent-foreground"
                    : isCurrent
                      ? "bg-primary text-primary-foreground"
                      : "bg-muted text-muted-foreground",
                )}
              >
                {isCompleted ? <Check className="h-3.5 w-3.5" aria-hidden="true" /> : step.id}
              </span>
              <span
                className={cn(
                  "text-sm font-medium",
                  isCurrent || isCompleted ? "text-foreground" : "text-muted-foreground",
                )}
              >
                {step.label}
              </span>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
