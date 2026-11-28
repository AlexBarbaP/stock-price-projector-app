import type { ValuationLabel } from "@/api/generated";
import { formatScore } from "@/lib/format";
import { cn } from "@/lib/utils";

/** The words of each Valuation label (glossary). */
export const LABEL_TEXT: Record<ValuationLabel, string> = {
  overpriced: "Overpriced",
  on_price: "On price",
  underpriced: "Underpriced",
};

/**
 * D00 colours and markers (bundle.css .ep-val*): Overpriced is a sell opportunity (green, filled
 * diamond), On price neutral (slate, filled dot), Underpriced hold (blue, hollow ring). Never red.
 * Literal class names so Tailwind finds them.
 */
const LABEL_STYLE: Record<
  ValuationLabel,
  { subtle: string; solid: string; marker: "diamond" | "dot" | "ring"; markerClass: string }
> = {
  overpriced: {
    subtle: "bg-valuation-overpriced-subtle text-valuation-overpriced-text",
    solid: "bg-valuation-overpriced text-valuation-overpriced-foreground",
    marker: "diamond",
    markerClass: "rotate-45 rounded-[1px] bg-valuation-overpriced",
  },
  on_price: {
    subtle: "bg-valuation-on-price-subtle text-valuation-on-price-text",
    solid: "bg-valuation-on-price text-valuation-on-price-foreground",
    marker: "dot",
    markerClass: "rounded-full bg-valuation-on-price",
  },
  underpriced: {
    subtle: "bg-valuation-underpriced-subtle text-valuation-underpriced-text",
    solid: "bg-valuation-underpriced text-valuation-underpriced-foreground",
    marker: "ring",
    markerClass: "rounded-full border-2 border-valuation-underpriced",
  },
};

/** On the solid fill the marker takes the label's foreground colour. */
const SOLID_MARKER: Record<ValuationLabel, string> = {
  overpriced: "rotate-45 rounded-[1px] bg-valuation-overpriced-foreground",
  on_price: "rounded-full bg-valuation-on-price-foreground",
  underpriced: "rounded-full border-2 border-valuation-underpriced-foreground",
};

/**
 * D00 ValuationBadge: a Valuation label with its word, a shape marker and an optional score from
 * the API. solid is for the single most important call-out per screen, never in tables.
 */
export function ValuationLabelBadge({
  label,
  score,
  solid = false,
  className,
}: {
  label: ValuationLabel;
  score?: number | null;
  solid?: boolean;
  className?: string;
}) {
  const style = LABEL_STYLE[label];
  return (
    <span
      data-label={label}
      data-solid={solid ? "true" : undefined}
      className={cn(
        "tnum inline-flex h-6 w-fit shrink-0 items-center gap-1.5 rounded-sm px-2 text-[13px] font-medium whitespace-nowrap",
        solid ? style.solid : style.subtle,
        className,
      )}
    >
      <span
        aria-hidden="true"
        data-marker={style.marker}
        className={cn("size-2 shrink-0", solid ? SOLID_MARKER[label] : style.markerClass)}
      />
      <span>{LABEL_TEXT[label]}</span>
      {score !== undefined && score !== null && (
        <span className="font-normal opacity-90">{formatScore(score)}</span>
      )}
    </span>
  );
}
