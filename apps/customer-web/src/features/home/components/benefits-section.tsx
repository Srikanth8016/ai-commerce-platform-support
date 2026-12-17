import * as React from "react";
import { ShieldCheck, Sparkles, Truck } from "lucide-react";

import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

const BENEFITS = [
  {
    icon: Truck,
    title: "Reliable Fulfillment",
    description:
      "Real-time warehouse inventory checks and end-to-end shipment tracking for every order.",
  },
  {
    icon: Sparkles,
    title: "Verified Customer Reviews",
    description:
      "Authentic ratings and verified-purchase badges help you shop with confidence.",
  },
  {
    icon: ShieldCheck,
    title: "Secure Account & Privacy",
    description:
      "Argon2id password protection, JWT access tokens, and instant session management.",
  },
];

export function BenefitsSection(): React.JSX.Element {
  return (
    <section aria-label="Platform highlights" className="grid gap-6 md:grid-cols-3">
      {BENEFITS.map((benefit) => {
        const Icon = benefit.icon;
        return (
          <Card key={benefit.title}>
            <CardHeader>
              <Icon className="h-6 w-6 text-accent" aria-hidden="true" />
              <CardTitle className="pt-2 text-lg">{benefit.title}</CardTitle>
              <CardDescription>{benefit.description}</CardDescription>
            </CardHeader>
          </Card>
        );
      })}
    </section>
  );
}
