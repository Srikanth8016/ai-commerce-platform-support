import * as React from "react";
import { AlertTriangle, Loader2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

interface CancelOrderDialogProps {
  orderNumber: string;
  isPending: boolean;
  onConfirm: (reason?: string) => void;
}

export function CancelOrderDialog({
  orderNumber,
  isPending,
  onConfirm,
}: CancelOrderDialogProps): React.JSX.Element {
  const [open, setOpen] = React.useState(false);
  const [reason, setReason] = React.useState("");

  const handleConfirm = (): void => {
    if (isPending) return;
    onConfirm(reason.trim() || undefined);
    setOpen(false);
  };

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button type="button" variant="destructive" size="sm" disabled={isPending}>
          Cancel order
        </Button>
      </DialogTrigger>

      <DialogContent>
        <div className="space-y-4">
          <div className="flex items-start gap-3">
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-destructive" aria-hidden="true" />
            <div className="space-y-1">
              <DialogTitle>Cancel order {orderNumber}?</DialogTitle>
              <DialogDescription>
                This will cancel your order and release reserved inventory. This action cannot be undone.
              </DialogDescription>
            </div>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="cancel-order-reason">Reason (optional)</Label>
            <Input
              id="cancel-order-reason"
              type="text"
              placeholder="Changed my mind, ordered by mistake..."
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              maxLength={255}
              disabled={isPending}
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <DialogClose asChild>
              <Button type="button" variant="outline" size="sm" disabled={isPending}>
                Keep order
              </Button>
            </DialogClose>
            <Button
              type="button"
              variant="destructive"
              size="sm"
              disabled={isPending}
              onClick={handleConfirm}
            >
              {isPending ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                  <span>Cancelling...</span>
                </>
              ) : (
                <span>Confirm cancellation</span>
              )}
            </Button>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}
