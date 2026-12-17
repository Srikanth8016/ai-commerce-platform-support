import * as React from "react";
import { useForm } from "react-hook-form";
import { Link, useNavigate } from "react-router-dom";
import { zodResolver } from "@hookform/resolvers/zod";
import { AlertCircle, RefreshCw, ShoppingBag } from "lucide-react";

import { FormField } from "@/components/common/form-field";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/features/auth/hooks/use-auth";
import { useCart } from "@/features/cart/hooks/use-cart";
import { AddressSelector } from "@/features/checkout/components/address-selector";
import { CheckoutOrderSummary } from "@/features/checkout/components/checkout-order-summary";
import { CheckoutSteps } from "@/features/checkout/components/checkout-steps";
import {
  PaymentMethodSelector,
  type CheckoutPaymentMode,
} from "@/features/checkout/components/payment-method-selector";
import { ShippingSelector } from "@/features/checkout/components/shipping-selector";
import {
  generateIdempotencyKey,
  usePlaceOrder,
} from "@/features/checkout/hooks/use-place-order";
import {
  checkoutFormSchema,
  type CheckoutFormValues,
} from "@/features/checkout/schemas/checkout.schemas";
import type { ShippingMethod } from "@/features/orders/types/order.types";
import { extractApiError } from "@/lib/api-client";

export function CheckoutPage(): React.JSX.Element {
  const navigate = useNavigate();
  const { user } = useAuth();
  const { data: cart, isLoading, isError, refetch } = useCart();
  const placeOrder = usePlaceOrder();
  const [submitError, setSubmitError] = React.useState<string | null>(null);
  const idempotencyKeyRef = React.useRef<string>(generateIdempotencyKey("chk"));

  const {
    register,
    handleSubmit,
    watch,
    setValue,
    formState: { errors },
  } = useForm<CheckoutFormValues>({
    resolver: zodResolver(checkoutFormSchema),
    defaultValues: {
      shipping_address: {
        full_name: user ? `${user.first_name} ${user.last_name}`.trim() : "",
        phone_number: user?.phone_number ?? "",
        line1: "",
        line2: "",
        city: "",
        state: "",
        postal_code: "",
        country: "US",
      },
      shipping_method: "standard",
      payment_mode: "card_sandbox",
      customer_notes: "",
    },
  });

  const shippingMethod = watch("shipping_method");
  const paymentMode = watch("payment_mode");

  const onSubmit = async (values: CheckoutFormValues): Promise<void> => {
    if (placeOrder.isPending || !cart || cart.items.length === 0 || cart.has_unavailable_items) {
      return;
    }

    setSubmitError(null);
    try {
      const result = await placeOrder.mutateAsync({
        checkoutPayload: {
          shipping_address: {
            ...values.shipping_address,
            line2: values.shipping_address.line2?.trim() || null,
          },
          billing_address: null,
          shipping_method: values.shipping_method,
          customer_notes: values.customer_notes?.trim() || null,
          idempotency_key: idempotencyKeyRef.current,
        },
        paymentMode: values.payment_mode,
      });

      navigate(`/orders/${result.order.id}`, { replace: true });
    } catch (error) {
      const detail = extractApiError(error);
      setSubmitError(detail.message || "Unable to place order. Please review your details.");
      // Rotate idempotency key after a failed checkout attempt so edited payloads don't collide.
      idempotencyKeyRef.current = generateIdempotencyKey("chk");
    }
  };

  if (isLoading) {
    return (
      <div className="space-y-6" aria-label="Loading checkout">
        <Skeleton className="h-16 w-full rounded-xl" />
        <div className="grid gap-8 lg:grid-cols-[1fr_360px]">
          <div className="space-y-6">
            <Skeleton className="h-72 w-full rounded-xl" />
            <Skeleton className="h-48 w-full rounded-xl" />
          </div>
          <Skeleton className="h-80 w-full rounded-xl" />
        </div>
      </div>
    );
  }

  if (isError || !cart) {
    return (
      <div
        role="alert"
        className="flex flex-col items-center justify-center rounded-xl border border-border bg-card px-6 py-16 text-center"
      >
        <AlertCircle className="h-10 w-10 text-destructive" aria-hidden="true" />
        <h1 className="mt-4 text-xl font-bold text-foreground">Unable to load checkout</h1>
        <p className="mt-1 max-w-md text-sm text-muted-foreground">
          There was a problem loading your cart for checkout. Please try again.
        </p>
        <Button type="button" variant="outline" className="mt-5" onClick={() => void refetch()}>
          <RefreshCw className="h-4 w-4" aria-hidden="true" />
          <span>Retry</span>
        </Button>
      </div>
    );
  }

  if (cart.items.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center rounded-xl border border-border bg-card px-6 py-16 text-center">
        <ShoppingBag className="h-12 w-12 text-muted-foreground" aria-hidden="true" />
        <h1 className="mt-4 text-xl font-bold text-foreground">Your cart is empty</h1>
        <p className="mt-2 max-w-md text-sm text-muted-foreground">
          Add items to your shopping cart before proceeding to checkout.
        </p>
        <Button asChild className="mt-6">
          <Link to="/products">Browse Catalog</Link>
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
          Checkout
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Review your delivery details, shipping preference, and payment option before placing your order.
        </p>
      </div>

      <CheckoutSteps currentStep={1} />

      {submitError ? (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-xl border border-destructive/30 bg-destructive/10 p-4 text-sm text-destructive"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{submitError}</span>
        </div>
      ) : null}

      <form
        onSubmit={(event) => void handleSubmit(onSubmit)(event)}
        noValidate
        className="grid gap-8 lg:grid-cols-[1fr_360px]"
      >
        <div className="space-y-6">
          <AddressSelector
            register={register}
            errors={errors.shipping_address}
            disabled={placeOrder.isPending}
          />

          <ShippingSelector
            value={shippingMethod}
            disabled={placeOrder.isPending}
            onChange={(method: ShippingMethod) =>
              setValue("shipping_method", method, { shouldDirty: true })
            }
          />

          <PaymentMethodSelector
            value={paymentMode}
            disabled={placeOrder.isPending}
            onChange={(mode: CheckoutPaymentMode) =>
              setValue("payment_mode", mode, { shouldDirty: true })
            }
          />

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Order Notes (Optional)</CardTitle>
            </CardHeader>
            <CardContent>
              <FormField
                id="checkout-notes"
                label="Delivery instructions"
                error={errors.customer_notes?.message}
              >
                <textarea
                  id="checkout-notes"
                  rows={3}
                  disabled={placeOrder.isPending}
                  placeholder="Leave at front desk or ring doorbell..."
                  className="w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground placeholder:text-muted-foreground focus-visible:border-accent disabled:opacity-50"
                  {...register("customer_notes")}
                />
              </FormField>
            </CardContent>
          </Card>
        </div>

        <CheckoutOrderSummary
          cart={cart}
          shippingMethod={shippingMethod}
          isSubmitting={placeOrder.isPending}
        />
      </form>
    </div>
  );
}
