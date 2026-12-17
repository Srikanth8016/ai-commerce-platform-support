import * as React from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { isAxiosError } from "axios";
import { AlertCircle, ArrowLeft, Package, RefreshCw } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useOrder } from "@/features/orders/hooks/use-order";
import { ReturnRequestForm } from "@/features/returns/components/return-request-form";
import { useCreateReturn } from "@/features/returns/hooks/use-create-return";
import type { ReturnRequestCreate } from "@/features/returns/types/return.types";
import { extractApiError } from "@/lib/api-client";

export function CreateReturnPage(): React.JSX.Element {
  const { orderId } = useParams<{ orderId: string }>();
  const navigate = useNavigate();
  const { data: order, isLoading, isError, error, refetch } = useOrder(orderId);
  const createReturn = useCreateReturn();
  const [serverError, setServerError] = React.useState<string | null>(null);

  const handleSubmit = async (payload: ReturnRequestCreate): Promise<void> => {
    setServerError(null);
    try {
      const created = await createReturn.mutateAsync(payload);
      navigate(`/account/returns/${created.id}`, { replace: true });
    } catch (err) {
      const detail = extractApiError(err);
      setServerError(detail.message || "Unable to submit return request.");
    }
  };

  if (isLoading) {
    return (
      <div className="space-y-6" aria-label="Loading return form">
        <Skeleton className="h-8 w-56" />
        <Skeleton className="h-64 w-full rounded-xl" />
      </div>
    );
  }

  const isNotFound =
    isAxiosError(error) &&
    (error.response?.status === 404 ||
      error.response?.status === 403 ||
      error.response?.status === 422);

  if (isNotFound || (!isError && !order)) {
    return (
      <div className="flex flex-col items-center justify-center rounded-xl border border-border bg-card px-6 py-16 text-center">
        <Package className="h-12 w-12 text-muted-foreground" aria-hidden="true" />
        <h1 className="mt-4 text-2xl font-bold text-foreground">Order not found</h1>
        <p className="mt-2 max-w-md text-sm text-muted-foreground">
          The requested order could not be found.
        </p>
        <Button asChild className="mt-6">
          <Link to="/account/orders">Back to Order History</Link>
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
        <Button type="button" variant="outline" className="mt-5" onClick={() => void refetch()}>
          <RefreshCw className="h-4 w-4" aria-hidden="true" />
          <span>Retry</span>
        </Button>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="space-y-2 border-b border-border pb-5">
        <Link
          to={`/account/orders/${order.id}`}
          className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          <span>Back to Order {order.order_number}</span>
        </Link>
        <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
          Request a Return
        </h1>
      </div>

      <ReturnRequestForm
        order={order}
        isSubmitting={createReturn.isPending}
        serverError={serverError}
        onSubmit={(payload) => void handleSubmit(payload)}
      />
    </div>
  );
}
