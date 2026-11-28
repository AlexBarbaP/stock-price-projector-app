import type { ValuationLabel } from "@/api/generated";
import { cn } from "@/lib/utils";
import { LABEL_TEXT } from "./labels";

/** D00 label colours; literal class names so Tailwind finds them. The text always names the label. */
const LABEL_CLASS: Record<ValuationLabel, string> = {
  overpriced:
    "border-valuation-overpriced bg-valuation-overpriced-subtle text-valuation-overpriced-text",
  on_price: "border-valuation-on-price bg-valuation-on-price-subtle text-valuation-on-price-text",
  underpriced:
    "border-valuation-underpriced bg-valuation-underpriced-subtle text-valuation-underpriced-text",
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
