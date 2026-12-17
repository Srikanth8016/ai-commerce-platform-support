import * as React from "react";
import { Link, useParams } from "react-router-dom";
import { isAxiosError } from "axios";
import { AlertCircle, ArrowLeft, Package, RefreshCw } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { OrderConfirmation } from "@/features/orders/components/order-confirmation";
import { useOrder, useOrderPayments } from "@/features/orders/hooks/use-order";

export function OrderConfirmationPage(): React.JSX.Element {
  const { orderId } = useParams<{ orderId: string }>();
  const { data: order, isLoading, isError, error, refetch } = useOrder(orderId);
  const { data: payments = [] } = useOrderPayments(order?.id);

  if (isLoading) {
    return (
      <div className="space-y-6" aria-label="Loading order confirmation">
        <Skeleton className="h-32 w-full rounded-2xl" />
        <div className="grid gap-8 lg:grid-cols-[1fr_360px]">
          <Skeleton className="h-64 w-full rounded-xl" />
          <Skeleton className="h-64 w-full rounded-xl" />
        </div>
      </div>
    );
  }

  const isNotFound =
    isAxiosError(error) && (error.response?.status === 404 || error.response?.status === 422);

  if (isNotFound || (!isError && !order)) {
    return (
      <div className="flex flex-col items-center justify-center rounded-xl border border-border bg-card px-6 py-16 text-center">
        <Package className="h-12 w-12 text-muted-foreground" aria-hidden="true" />
        <h1 className="mt-4 text-2xl font-bold text-foreground">Order not found</h1>
        <p className="mt-2 max-w-md text-sm text-muted-foreground">
          The order you requested could not be found or does not belong to your account.
        </p>
        <Button asChild className="mt-6">
          <Link to="/products">
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>Back to Catalog</span>
          </Link>
        </Button>
      </div>
    );
  }

  if (isError || !order) {
    return (
      <div
        role="alert"
        className="flex flex-col items-center justify-center rounded-xl border border-border bg-card px-6 py-16 text-center"
      >
        <AlertCircle className="h-12 w-12 text-destructive" aria-hidden="true" />
        <h1 className="mt-4 text-xl font-bold text-foreground">Unable to load order</h1>
        <p className="mt-2 max-w-md text-sm text-muted-foreground">
          There was a problem retrieving your order details.
        </p>
        <Button type="button" variant="outline" className="mt-5" onClick={() => void refetch()}>
          <RefreshCw className="h-4 w-4" aria-hidden="true" />
          <span>Retry</span>
        </Button>
      </div>
    );
  }

  return <OrderConfirmation order={order} payments={payments} />;
}
