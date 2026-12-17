import * as React from "react";

import { BenefitsSection } from "@/features/home/components/benefits-section";
import { CategorySection } from "@/features/home/components/category-section";
import { FeaturedProducts } from "@/features/home/components/featured-products";
import { HeroSection } from "@/features/home/components/hero-section";
import { PromoBanner } from "@/features/home/components/promo-banner";

export function HomePage(): React.JSX.Element {
  return (
    <div className="space-y-14">
      <HeroSection />
      <CategorySection />
      <FeaturedProducts />
      <PromoBanner />
      <BenefitsSection />
    </div>
  );
}
