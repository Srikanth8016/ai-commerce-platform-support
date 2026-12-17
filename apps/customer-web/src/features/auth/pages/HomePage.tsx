import * as React from "react";
import { Link } from "react-router-dom";
import { ShieldCheck, ShoppingBag, Sparkles, Truck } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuth } from "@/features/auth/hooks/use-auth";

export function HomePage(): React.JSX.Element {
  const { isAuthenticated, user } = useAuth();

  return (
    <div className="space-y-12">
      <section className="rounded-2xl border border-border bg-card px-6 py-12 shadow-xs sm:px-10 lg:py-16">
        <div className="max-w-2xl space-y-5">
          <Badge variant="secondary">Phase 4.1 Storefront Foundation</Badge>
          <h1 className="text-3xl font-bold tracking-tight text-foreground sm:text-4xl">
            Modern shopping backed by reliable fulfillment &amp; intelligent support.
          </h1>
          <p className="text-base text-muted-foreground sm:text-lg">
            {isAuthenticated && user
              ? `Welcome back, ${user.first_name}. Your account is ready while our product catalog and checkout experiences roll out.`
              : "Create an account or sign in to manage your profile. Product catalog, cart, and AI shopping assistance are coming in the next frontend phases."}
          </p>
          <div className="flex flex-wrap gap-3 pt-1">
            {isAuthenticated ? (
              <>
                <Button asChild size="lg">
                  <Link to="/account">Go to my account</Link>
                </Button>
                <Button asChild variant="outline" size="lg">
                  <Link to="/account/profile">Manage profile</Link>
                </Button>
              </>
            ) : (
              <>
                <Button asChild size="lg">
                  <Link to="/register">Create account</Link>
                </Button>
                <Button asChild variant="outline" size="lg">
                  <Link to="/login">Sign in</Link>
                </Button>
              </>
            )}
          </div>
        </div>
      </section>

      <section aria-label="Platform highlights" className="grid gap-6 md:grid-cols-3">
        <Card>
          <CardHeader>
            <ShoppingBag className="h-6 w-6 text-accent" aria-hidden="true" />
            <CardTitle className="pt-2 text-lg">Curated Catalog</CardTitle>
            <CardDescription>
              Multi-category browsing, verified customer reviews, and real-time warehouse stock.
            </CardDescription>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            Storefront catalog views arrive in Phase 4.2.
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <Truck className="h-6 w-6 text-accent" aria-hidden="true" />
            <CardTitle className="pt-2 text-lg">End-to-End Tracking</CardTitle>
            <CardDescription>
              Atomic checkout, multi-shipment fulfillment tracking, and self-service returns.
            </CardDescription>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            Order and shipment pages arrive in Phase 4.3.
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <ShieldCheck className="h-6 w-6 text-accent" aria-hidden="true" />
            <CardTitle className="pt-2 text-lg">Secure Account</CardTitle>
            <CardDescription>
              Argon2id password protection, JWT access tokens, and instant session revocation.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex items-center gap-1.5 text-xs text-accent">
            <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Active in Phase 4.1</span>
          </CardContent>
        </Card>
      </section>
    </div>
  );
}
