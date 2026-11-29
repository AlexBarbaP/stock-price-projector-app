import * as DialogPrimitive from "@radix-ui/react-dialog";
import { X } from "lucide-react";
import * as React from "react";
import { cn } from "@/lib/utils";
import { useReturnFocus } from "@/lib/useReturnFocus";
import { Button } from "./button";

/**
 * D00 Sheet (shadcn Sheet, side right, bundle.css .ep-sheet): a form that edits one record while
 * the list behind stays in view. 480px; a header with the title, one-line subtitle and close
 * button; a scrolling body; a footer with Cancel (secondary) and the primary action.
 */
const Sheet = DialogPrimitive.Root;
const SheetTrigger = DialogPrimitive.Trigger;
const SheetClose = DialogPrimitive.Close;

type SheetContentProps = Omit<React.ComponentProps<typeof DialogPrimitive.Content>, "title"> & {
  title: React.ReactNode;
  subtitle?: React.ReactNode;
  footer?: React.ReactNode;
};

function SheetContent({
  className,
  title,
  subtitle,
  footer,
  children,
  onOpenAutoFocus,
  onCloseAutoFocus,
  ...props
}: SheetContentProps) {
  const focus = useReturnFocus({ onOpenAutoFocus, onCloseAutoFocus });
  return (
    <DialogPrimitive.Portal>
      <DialogPrimitive.Overlay className="fixed inset-0 z-50 bg-overlay" />
      <DialogPrimitive.Content
        data-slot="sheet-content"
        // Without a subtitle there is no description to point at.
        {...(subtitle === undefined ? { "aria-describedby": undefined } : {})}
        className={cn(
          "fixed inset-y-0 right-0 z-50 flex w-(--sheet-width) max-w-full flex-col bg-popover text-popover-foreground shadow-lg",
          className,
        )}
        {...props}
        {...focus}
      >
        <div className="relative flex flex-col gap-1 border-b border-border px-6 pt-6 pb-4 pr-14">
          <DialogPrimitive.Title className="text-section-title">{title}</DialogPrimitive.Title>
          {subtitle !== undefined && (
            <DialogPrimitive.Description className="text-small text-muted-foreground">
              {subtitle}
            </DialogPrimitive.Description>
          )}
          <DialogPrimitive.Close asChild>
            <Button
              variant="ghost"
              size="icon"
              aria-label="Close"
              className="absolute top-4 right-4"
            >
              <X aria-hidden="true" />
            </Button>
          </DialogPrimitive.Close>
        </div>
        <div className="flex flex-1 flex-col gap-4 overflow-auto p-6">{children}</div>
        {footer && (
          <div className="flex justify-end gap-2 border-t border-border px-6 py-4">{footer}</div>
        )}
      </DialogPrimitive.Content>
    </DialogPrimitive.Portal>
  );
}

export { Sheet, SheetTrigger, SheetClose, SheetContent };
