import type { ValuationLabel } from "@/api/generated";
import { cn } from "@/lib/utils";
import { LABEL_TEXT } from "./labels";

/** D00 label colours; literal class names so Tailwind finds them. The text always names the label. */
const LABEL_CLASS: Record<ValuationLabel, string> = {
  overpriced: "border-label-overpriced text-label-overpriced",
  on_price: "border-label-on-price text-label-on-price",
  underpriced: "border-label-underpriced text-label-underpriced",
};

/** A Valuation label as a badge (D00, D02, D08). */
export function ValuationLabelBadge({
  label,
  className,
}: {
  label: ValuationLabel;
  className?: string;
}) {
  return (
    <span
      data-label={label}
      className={cn(
        "inline-flex items-center rounded-md border px-2 py-0.5 text-sm font-medium",
        LABEL_CLASS[label],
        className,
      )}
    >
      {LABEL_TEXT[label]}
    </span>
  );
}
