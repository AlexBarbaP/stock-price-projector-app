import { AlertCircle, AlertTriangle, CheckCircle2, Info, type LucideIcon } from "lucide-react";
import * as React from "react";
import { cn } from "@/lib/utils";

export type AlertTone = "info" | "warning" | "error" | "success";

const TONE: Record<AlertTone, { className: string; Icon: LucideIcon }> = {
  info: {
    className: "border-status-info-border bg-status-info-subtle text-status-info-text",
    Icon: Info,
  },
  warning: {
    className: "border-status-warning-border bg-status-warning-subtle text-status-warning-text",
    Icon: AlertTriangle,
  },
  error: {
    className: "border-status-error-border bg-status-error-subtle text-status-error-text",
    Icon: AlertCircle,
  },
  success: {
    className: "border-status-success-border bg-status-success-subtle text-status-success-text",
    Icon: CheckCircle2,
  },
};

type AlertProps = Omit<React.ComponentProps<"div">, "title"> & {
  tone: AlertTone;
  title?: React.ReactNode;
  /** One optional action (a link button) on the right. */
  action?: React.ReactNode;
};

/**
 * D00 InlineWarning (shadcn Alert, bundle.css .ep-alert): a status tone with its icon, an optional
 * title and the message. An error blocks progress, so it is an alert; the other tones are a status.
 */
function Alert({ tone, title, action, children, className, ...props }: AlertProps) {
  const { className: toneClass, Icon } = TONE[tone];
  return (
    <div
      data-slot="alert"
      data-tone={tone}
      role={tone === "error" ? "alert" : "status"}
      className={cn(
        "flex items-start gap-3 rounded-lg border px-4 py-3 text-small",
        toneClass,
        className,
      )}
      {...props}
    >
      <Icon aria-hidden="true" className="mt-px size-4 shrink-0" />
      <div className="flex min-w-0 flex-col gap-0.5">
        {title && <p className="text-body-strong font-semibold">{title}</p>}
        <div>{children}</div>
      </div>
      {action && <div className="ml-auto shrink-0">{action}</div>}
    </div>
  );
}

export { Alert };
