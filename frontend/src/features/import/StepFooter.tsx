import { AlertCircle, Info } from "lucide-react";
import { cloneElement, isValidElement, useId, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

/**
 * The step footer (.stepfoot) inside each step card: Back on the left; the reason and the primary
 * action on the right. A blocking reason is in the error tone with its icon.
 */
export function StepFooter({
  onBack,
  why,
  blocking = false,
  icon = true,
  action,
}: {
  onBack?: () => void;
  why?: ReactNode;
  blocking?: boolean;
  /** False for a plain hint the design draws without the icon (the Upload-detected "Next, ..."). */
  icon?: boolean;
  action: ReactNode;
}) {
  const Icon = blocking ? AlertCircle : Info;
  const whyId = useId();
  const reason = why && (
    <p
      id={whyId}
      className={cn(
        "flex max-w-[640px] items-start gap-2 text-small",
        blocking ? "text-status-error-text" : "text-muted-foreground",
      )}
    >
      {icon && <Icon aria-hidden="true" className="mt-0.5 size-4 shrink-0" />}
      <span>{why}</span>
    </p>
  );
  const described =
    why && isValidElement<{ "aria-describedby"?: string }>(action)
      ? cloneElement(action, { "aria-describedby": whyId })
      : action;
  return (
    <div className="flex items-center justify-between gap-4 border-t border-border px-5 py-4">
      {onBack ? (
        <>
          <Button variant="outline" onClick={onBack}>
            Back
          </Button>
          <div className="flex items-center gap-4">
            {reason}
            {described}
          </div>
        </>
      ) : (
        <>
          {reason ?? <div />}
          {described}
        </>
      )}
    </div>
  );
}

/** The design's `.ep-sym`: the product name over its ISIN in mono (Grill Decision 16). */
export function ProductName({
  name,
  isin,
  muted = false,
}: {
  name: string;
  isin: string;
  muted?: boolean;
}) {
  return (
    <span className="flex flex-col">
      <span className={cn("font-medium", muted && "text-muted-foreground")}>{name}</span>
      <span className="font-mono text-[11px] leading-4 text-muted-foreground">{isin}</span>
    </span>
  );
}
