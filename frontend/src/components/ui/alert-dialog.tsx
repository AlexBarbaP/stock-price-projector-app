import * as AlertDialogPrimitive from "@radix-ui/react-alert-dialog";
import * as React from "react";
import { useReturnFocus } from "@/lib/useReturnFocus";
import { Button } from "./button";

type ConfirmDialogProps = {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** The question: "Delete this transaction?". */
  title: React.ReactNode;
  /** Exactly what is affected and the consequence. */
  description: React.ReactNode;
  /** Names the verb: "Delete transaction". */
  confirmLabel: string;
  /** A lucide icon before the label (the bin on "Delete transaction"). */
  confirmIcon?: React.ReactNode;
  onConfirm: () => void;
  /** The action keeps its place and shows this label while it runs ("Deleting…"). */
  pending?: boolean;
  pendingLabel?: string;
  /** destructive (default) for Delete; default for a confirmation that removes nothing. */
  variant?: "destructive" | "default";
  /** Extra content under the description, such as a problem returned by the API. */
  children?: React.ReactNode;
};

/**
 * D00 Dialog for confirmations (shadcn AlertDialog on Radix): the title is the question, Cancel
 * (secondary) then the action, right-aligned. Focus starts on Cancel; Esc closes. 440px,
 * radius-xl, shadow-lg on the overlay scrim. The action does not close the dialog by itself; the
 * caller closes it when the work is done.
 */
function ConfirmDialog({
  open,
  onOpenChange,
  title,
  description,
  confirmLabel,
  confirmIcon,
  onConfirm,
  pending = false,
  pendingLabel,
  variant = "destructive",
  children,
}: ConfirmDialogProps) {
  const focus = useReturnFocus({});
  return (
    <AlertDialogPrimitive.Root open={open} onOpenChange={onOpenChange}>
      <AlertDialogPrimitive.Portal>
        <AlertDialogPrimitive.Overlay className="fixed inset-0 z-50 bg-overlay" />
        <AlertDialogPrimitive.Content
          data-slot="confirm-dialog"
          {...focus}
          className="fixed top-1/2 left-1/2 z-50 flex w-(--dialog-width) max-w-[calc(100%-2rem)] -translate-x-1/2 -translate-y-1/2 flex-col gap-4 rounded-xl bg-popover p-6 text-popover-foreground shadow-lg"
        >
          <div className="flex flex-col gap-1.5">
            <AlertDialogPrimitive.Title className="text-section-title">
              {title}
            </AlertDialogPrimitive.Title>
            <AlertDialogPrimitive.Description className="text-body text-muted-foreground">
              {description}
            </AlertDialogPrimitive.Description>
          </div>
          {children}
          <div className="flex justify-end gap-2">
            <AlertDialogPrimitive.Cancel asChild>
              <Button variant="secondary">Cancel</Button>
            </AlertDialogPrimitive.Cancel>
            <Button
              variant={variant}
              disabled={pending}
              onClick={(event) => {
                event.preventDefault();
                onConfirm();
              }}
            >
              {confirmIcon}
              {pending && pendingLabel ? pendingLabel : confirmLabel}
            </Button>
          </div>
        </AlertDialogPrimitive.Content>
      </AlertDialogPrimitive.Portal>
    </AlertDialogPrimitive.Root>
  );
}

export { ConfirmDialog };
