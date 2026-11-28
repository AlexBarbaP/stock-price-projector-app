import { Info } from "lucide-react";
import { cn } from "@/lib/utils";

/** PRD F35: the exact sentence, never shortened or dismissible. */
export const ADVICE_NOTICE = "Estimates based on historical prices, not investment advice.";

/**
 * D00 AdviceNotice (bundle.css .ep-advice): on every screen or panel that shows targets, scores or
 * plans, one per panel. block: muted box with the info icon at the foot of a page or panel;
 * inline: no fill, for a tight card header or footer.
 */
export function AdviceNotice({
  variant = "block",
  className,
}: {
  variant?: "block" | "inline";
  className?: string;
}) {
  return (
    <p
      role="note"
      data-variant={variant}
      className={cn(
        "flex items-center gap-2 text-xs text-muted-foreground",
        variant === "block" && "rounded-md bg-muted px-3 py-2",
        className,
      )}
    >
      <Info aria-hidden="true" className="size-3.5 shrink-0" />
      {ADVICE_NOTICE}
    </p>
  );
}
