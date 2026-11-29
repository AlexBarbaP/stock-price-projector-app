import { AlertCircle, Info } from "lucide-react";
import type { ReactNode } from "react";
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
  action,
}: {
  onBack?: () => void;
  why?: ReactNode;
  blocking?: boolean;
  action: ReactNode;
}) {
  const Icon = blocking ? AlertCircle : Info;
  return (
    <div className="flex items-center justify-between gap-4 border-t border-border px-5 py-4">
      <div>
        {onBack && (
          <Button variant="outline" onClick={onBack}>
            Back
          </Button>
        )}
      </div>
      <div className="flex items-center gap-4">
        {why && (
          <p
            className={cn(
              "flex max-w-[640px] items-start gap-2 text-small",
              blocking ? "text-status-error-text" : "text-muted-foreground",
            )}
          >
            <Icon aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
            <span>{why}</span>
          </p>
        )}
        {action}
      </div>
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
