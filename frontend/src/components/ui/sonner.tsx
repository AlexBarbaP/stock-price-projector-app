import { AlertCircle, CheckCircle2 } from "lucide-react";
import type { ReactNode } from "react";
import { toast, Toaster as Sonner, type ToasterProps } from "sonner";

/**
 * D00 Toast (shadcn Sonner, bundle.css .ep-toast): short confirmations bottom-right. Mount one
 * Toaster at the app root and call showToast. Success dismisses after 5 s; an error stays until
 * closed. An error always has the Close button; a success has it when `closable` (Settings-saved
 * draws one). Never put a figure the owner must act on only in a toast.
 */
function Toaster(props: ToasterProps) {
  return (
    <Sonner
      theme="light"
      position="bottom-right"
      toastOptions={{
        unstyled: true,
        closeButtonAriaLabel: "Close",
        classNames: {
          toast:
            "flex w-[356px] items-start gap-3 rounded-lg border border-border bg-popover p-4 text-small text-popover-foreground shadow-md",
          title: "text-body-strong font-semibold",
          description: "text-small text-muted-foreground",
          icon: "mt-0.5 shrink-0",
          closeButton:
            "order-last ml-auto rounded-sm p-0.5 text-muted-foreground hover:bg-accent hover:text-foreground",
        },
      }}
      {...props}
    />
  );
}

export type ToastTone = "success" | "error";

const SUCCESS_DURATION_MS = 5_000;

/** Shows a toast: the title in body-strong, one optional muted detail line. */
function showToast({
  tone,
  title,
  description,
  closable = tone === "error",
}: {
  tone: ToastTone;
  title: string;
  description?: ReactNode;
  /** Show the ghost Close button; always on for an error. */
  closable?: boolean;
}) {
  const icon =
    tone === "success" ? (
      <CheckCircle2 aria-hidden="true" data-tone="success" className="size-4 text-status-success" />
    ) : (
      <AlertCircle aria-hidden="true" data-tone="error" className="size-4 text-status-error" />
    );
  return toast(title, {
    description,
    icon,
    duration: tone === "success" ? SUCCESS_DURATION_MS : Infinity,
    closeButton: closable || tone === "error",
  });
}

export { Toaster, showToast };
