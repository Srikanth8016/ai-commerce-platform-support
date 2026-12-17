import * as React from "react";
import * as Dialog from "@radix-ui/react-dialog";
import { zodResolver } from "@hookform/resolvers/zod";
import { X } from "lucide-react";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  useAdjustStock,
  useReceiveStock,
} from "@/features/inventory/hooks/use-inventory-mutations";
import { extractApiError } from "@/lib/api-client";

const adjustmentSchema = z
  .object({
    mode: z.enum(["adjust", "receive"]),
    quantity: z.coerce
      .number({ invalid_type_error: "Quantity must be a valid integer" })
      .int("Quantity must be a whole number")
      .refine((val) => val !== 0, "Quantity cannot be zero"),
    reason: z.string().trim().max(255, "Reason must be 255 characters or less"),
    reference_id: z.string().trim().max(128).optional(),
    notes: z.string().trim().max(2000).optional(),
  })
  .refine(
    (data) => {
      if (data.mode === "receive") {
        return data.quantity > 0;
      }
      return data.reason.length >= 3;
    },
    {
      message: "For stock adjustments, reason must be at least 3 characters (and receive quantity must be positive)",
      path: ["reason"],
    },
  )
  .refine(
    (data) => !(data.mode === "receive" && data.quantity <= 0),
    {
      message: "Receive quantity must be greater than zero",
      path: ["quantity"],
    },
  );

type AdjustmentFormValues = z.infer<typeof adjustmentSchema>;

interface StockAdjustmentDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  inventoryId: string;
  warehouseCode: string;
  currentOnHand: number;
}

export function StockAdjustmentDialog({
  open,
  onOpenChange,
  inventoryId,
  warehouseCode,
  currentOnHand,
}: StockAdjustmentDialogProps): React.JSX.Element {
  const adjustMutation = useAdjustStock(inventoryId);
  const receiveMutation = useReceiveStock(inventoryId);
  const [confirming, setConfirming] = React.useState(false);
  const [serverError, setServerError] = React.useState<string | null>(null);

  const {
    register,
    handleSubmit,
    watch,
    reset,
    formState: { errors },
  } = useForm<AdjustmentFormValues>({
    resolver: zodResolver(adjustmentSchema),
    defaultValues: {
      mode: "adjust",
      quantity: 0,
      reason: "",
      reference_id: "",
      notes: "",
    },
  });

  const mode = watch("mode");
  const quantity = watch("quantity");
  const isPending = adjustMutation.isPending || receiveMutation.isPending;

  React.useEffect(() => {
    if (!open) {
      setConfirming(false);
      setServerError(null);
      reset();
    }
  }, [open, reset]);

  const handleFormSubmit = async (values: AdjustmentFormValues): Promise<void> => {
    if (!confirming) {
      setConfirming(true);
      return;
    }

    setServerError(null);
    try {
      if (values.mode === "receive") {
        await receiveMutation.mutateAsync({
          quantity: values.quantity,
          reason: values.reason || "Supplier stock receipt",
          reference_id: values.reference_id || null,
          notes: values.notes || null,
        });
        toast.success(`Received +${values.quantity} units in ${warehouseCode}.`);
      } else {
        await adjustMutation.mutateAsync({
          adjustment: values.quantity,
          reason: values.reason,
          reference_id: values.reference_id || null,
          notes: values.notes || null,
        });
        toast.success(
          `Adjusted stock by ${values.quantity > 0 ? `+${values.quantity}` : values.quantity} in ${warehouseCode}.`,
        );
      }
      onOpenChange(false);
    } catch (error) {
      setServerError(extractApiError(error).message);
      setConfirming(false);
    }
  };

  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-black/50 backdrop-blur-[1px]" />
        <Dialog.Content className="fixed top-1/2 left-1/2 z-50 w-[calc(100%-2rem)] max-w-lg -translate-x-1/2 -translate-y-1/2 rounded-xl border border-border bg-card p-6 text-card-foreground shadow-lg">
          <div className="flex items-start justify-between gap-3">
            <div>
              <Dialog.Title className="text-lg font-semibold text-foreground">
                Stock Adjustment ({warehouseCode})
              </Dialog.Title>
              <Dialog.Description className="text-sm text-muted-foreground">
                Current on-hand quantity: {currentOnHand}. All changes append an immutable
                ledger transaction.
              </Dialog.Description>
            </div>
            <Dialog.Close asChild>
              <Button
                type="button"
                variant="ghost"
                size="icon"
                aria-label="Close stock adjustment dialog"
              >
                <X className="h-4 w-4" />
              </Button>
            </Dialog.Close>
          </div>

          <form onSubmit={handleSubmit(handleFormSubmit)} className="mt-4 space-y-4" noValidate>
            {serverError ? (
              <div
                role="alert"
                className="rounded-lg border border-destructive/40 bg-red-50 px-3 py-2 text-sm text-destructive"
              >
                {serverError}
              </div>
            ) : null}

            <div className="space-y-1.5">
              <Label htmlFor="adj-mode">Operation type</Label>
              <select
                id="adj-mode"
                {...register("mode")}
                disabled={confirming}
                className="flex h-10 w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground focus-visible:border-accent"
              >
                <option value="adjust">Manual Adjustment (+/-)</option>
                <option value="receive">Receive Purchase Stock (+)</option>
              </select>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="adj-qty">
                {mode === "receive" ? "Quantity to receive *" : "Adjustment delta (+/-) *"}
              </Label>
              <Input
                id="adj-qty"
                type="number"
                disabled={confirming}
                aria-invalid={Boolean(errors.quantity)}
                {...register("quantity")}
                placeholder={mode === "receive" ? "e.g., 25" : "e.g., -3 or 10"}
              />
              {errors.quantity ? (
                <p className="text-xs text-destructive">{errors.quantity.message}</p>
              ) : null}
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="adj-reason">
                Reason {mode === "adjust" ? "*" : "(optional)"}
              </Label>
              <Input
                id="adj-reason"
                disabled={confirming}
                aria-invalid={Boolean(errors.reason)}
                {...register("reason")}
                placeholder="e.g., Cycle count correction"
              />
              {errors.reason ? (
                <p className="text-xs text-destructive">{errors.reason.message}</p>
              ) : null}
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="adj-ref">Reference ID (optional)</Label>
              <Input
                id="adj-ref"
                disabled={confirming}
                {...register("reference_id")}
                placeholder="e.g., PO-2026-104"
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="adj-notes">Notes (optional)</Label>
              <textarea
                id="adj-notes"
                rows={2}
                disabled={confirming}
                {...register("notes")}
                className="flex w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground focus-visible:border-accent"
              />
            </div>

            {confirming ? (
              <div className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900">
                Confirm {mode === "receive" ? `receiving +${quantity}` : `adjusting by ${quantity}`}{" "}
                units in warehouse <strong>{warehouseCode}</strong>?
              </div>
            ) : null}

            <div className="flex flex-wrap items-center justify-end gap-2 border-t border-border pt-4">
              {confirming ? (
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => setConfirming(false)}
                  disabled={isPending}
                >
                  Edit
                </Button>
              ) : (
                <Dialog.Close asChild>
                  <Button type="button" variant="outline" disabled={isPending}>
                    Cancel
                  </Button>
                </Dialog.Close>
              )}

              <Button type="submit" disabled={isPending}>
                {isPending
                  ? "Submitting..."
                  : confirming
                    ? "Confirm & Apply"
                    : "Review Adjustment"}
              </Button>
            </div>
          </form>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
