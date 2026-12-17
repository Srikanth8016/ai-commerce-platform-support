import * as React from "react";
import { AlertCircle, Loader2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { Order } from "@/features/orders/types/order.types";
import type {
  ReturnReason,
  ReturnRequestCreate,
} from "@/features/returns/types/return.types";
import { formatPrice } from "@/lib/utils";

const RETURN_REASONS: Array<{ value: ReturnReason; label: string }> = [
  { value: "defective", label: "Defective or not working" },
  { value: "damaged", label: "Damaged during delivery" },
  { value: "wrong_item", label: "Wrong item received" },
  { value: "missing_item", label: "Missing parts or item" },
  { value: "size_or_fit", label: "Size or fit issue" },
  { value: "not_as_described", label: "Not as described" },
  { value: "changed_mind", label: "Changed mind" },
  { value: "other", label: "Other" },
];

interface ReturnRequestFormProps {
  order: Order;
  isSubmitting: boolean;
  serverError: string | null;
  onSubmit: (payload: ReturnRequestCreate) => void;
}

export function ReturnRequestForm({
  order,
  isSubmitting,
  serverError,
  onSubmit,
}: ReturnRequestFormProps): React.JSX.Element {
  const [selectedItems, setSelectedItems] = React.useState<Record<string, number>>({});
  const [returnReason, setReturnReason] = React.useState<ReturnReason>("defective");
  const [description, setDescription] = React.useState("");
  const [validationError, setValidationError] = React.useState<string | null>(null);

  const handleToggleItem = (orderItemId: string, maxQuantity: number): void => {
    setValidationError(null);
    setSelectedItems((prev) => {
      if (orderItemId in prev) {
        const next = { ...prev };
        delete next[orderItemId];
        return next;
      }
      return { ...prev, [orderItemId]: Math.min(1, maxQuantity) };
    });
  };

  const handleQuantityChange = (
    orderItemId: string,
    rawValue: string,
    maxQuantity: number,
  ): void => {
    setValidationError(null);
    const parsed = Number.parseInt(rawValue, 10);
    if (!Number.isFinite(parsed)) {
      return;
    }
    const clamped = Math.max(1, Math.min(maxQuantity, parsed));
    setSelectedItems((prev) => ({ ...prev, [orderItemId]: clamped }));
  };

  const handleSubmit = (event: React.FormEvent<HTMLFormElement>): void => {
    event.preventDefault();
    if (isSubmitting) return;

    const entries = Object.entries(selectedItems);
    if (entries.length === 0) {
      setValidationError("Select at least one item to return.");
      return;
    }

    for (const [orderItemId, quantity] of entries) {
      const orderItem = order.items.find((i) => i.id === orderItemId);
      if (!orderItem || quantity < 1 || quantity > orderItem.quantity) {
        setValidationError("Return quantity must be between 1 and the ordered quantity.");
        return;
      }
    }

    setValidationError(null);
    onSubmit({
      order_id: order.id,
      return_reason: returnReason,
      customer_description: description.trim() || null,
      items: entries.map(([order_item_id, quantity]) => ({
        order_item_id,
        quantity,
      })),
    });
  };

  return (
    <form onSubmit={handleSubmit} noValidate className="space-y-6">
      {validationError || serverError ? (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-xl border border-destructive/30 bg-destructive/10 p-4 text-sm text-destructive"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{validationError ?? serverError}</span>
        </div>
      ) : null}

      <Card>
        <CardHeader>
          <CardTitle className="text-lg">1. Select Items to Return</CardTitle>
          <CardDescription>
            Choose items from order {order.order_number} and specify quantities. The backend validates final return eligibility and window policies.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {order.items.map((item) => {
            const isSelected = item.id in selectedItems;
            const qty = selectedItems[item.id] ?? 1;
            return (
              <div
                key={item.id}
                className="flex flex-col justify-between gap-3 rounded-lg border border-border p-4 sm:flex-row sm:items-center"
              >
                <label className="flex cursor-pointer items-start gap-3">
                  <input
                    type="checkbox"
                    checked={isSelected}
                    disabled={isSubmitting}
                    onChange={() => handleToggleItem(item.id, item.quantity)}
                    className="mt-1 h-4 w-4 accent-accent"
                  />
                  <div className="space-y-0.5">
                    <p className="text-sm font-semibold text-foreground">
                      {item.product_name_snapshot}
                    </p>
                    {item.variant_name_snapshot ? (
                      <p className="text-xs text-muted-foreground">
                        Option: {item.variant_name_snapshot}
                      </p>
                    ) : null}
                    <p className="text-xs text-muted-foreground">
                      Ordered: {item.quantity} &middot; Unit price:{" "}
                      {formatPrice(item.unit_price, item.currency)}
                    </p>
                  </div>
                </label>

                {isSelected ? (
                  <div className="flex items-center gap-2 pl-7 sm:pl-0">
                    <Label htmlFor={`return-qty-${item.id}`} className="text-xs">
                      Return qty (max {item.quantity})
                    </Label>
                    <Input
                      id={`return-qty-${item.id}`}
                      type="number"
                      min={1}
                      max={item.quantity}
                      value={qty}
                      disabled={isSubmitting}
                      onChange={(e) =>
                        handleQuantityChange(item.id, e.target.value, item.quantity)
                      }
                      className="h-9 w-20"
                    />
                  </div>
                ) : null}
              </div>
            );
          })}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-lg">2. Return Reason &amp; Details</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-1.5">
            <Label htmlFor="return-reason-select">Reason for return</Label>
            <select
              id="return-reason-select"
              value={returnReason}
              disabled={isSubmitting}
              onChange={(e) => setReturnReason(e.target.value as ReturnReason)}
              className="flex h-10 w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground focus-visible:border-accent disabled:opacity-50"
            >
              {RETURN_REASONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="return-description">Additional details (optional)</Label>
            <textarea
              id="return-description"
              rows={3}
              maxLength={2000}
              disabled={isSubmitting}
              placeholder="Describe the issue or reason for your return..."
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground placeholder:text-muted-foreground focus-visible:border-accent disabled:opacity-50"
            />
          </div>
        </CardContent>
      </Card>

      <div className="flex justify-end">
        <Button type="submit" size="lg" disabled={isSubmitting}>
          {isSubmitting ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              <span>Submitting return...</span>
            </>
          ) : (
            <span>Submit Return Request</span>
          )}
        </Button>
      </div>
    </form>
  );
}
