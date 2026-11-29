import { useId, type ReactNode } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";

type KpiTileProps = {
  label: string;
  /** The figure, already formatted (lib/format) from the API value. */
  value: ReactNode;
  /** A right slot beside the label: a DataAgeBadge or the year. */
  labelSlot?: ReactNode;
  /** One or two supporting lines: a signed change (with its sign in text) or context. */
  sub?: ReactNode;
  /** The value's place shows a skeleton of the same shape. */
  loading?: boolean;
  /** "figure" is a plain 24px figure without the card (a figures row inside another card). */
  variant?: "card" | "figure";
  /** A mark before the label (a legend swatch). */
  labelIcon?: ReactNode;
  /** Under the figures: a Progress bar or one action. */
  children?: ReactNode;
  /** The label's heading level: 2 under a page h1 (Dashboard), 3 inside a section. */
  headingLevel?: 2 | 3;
  className?: string;
};

/**
 * D00 KpiTile (bundle.css .ep-kpi): a card with one headline figure in the kpi style (28/36,
 * semibold, tabular), its 13px label with an optional right slot, and a sub line.
 */
export function KpiTile({
  label,
  value,
  labelSlot,
  sub,
  loading = false,
  children,
  headingLevel = 2,
  variant = "card",
  labelIcon,
  className,
}: KpiTileProps) {
  const labelId = useId();
  const Heading = headingLevel === 2 ? "h2" : "h3";
  return (
    <section
      aria-labelledby={labelId}
      aria-busy={loading ? "true" : undefined}
      data-slot="kpi-tile"
      className={cn(
        "flex flex-col",
        // The figure variant stacks label, figure and caption with no gap, as the design does.
        variant === "card" ? "gap-2" : "gap-0",
        variant === "card" &&
          "rounded-lg border border-border bg-card p-5 text-card-foreground shadow-sm",
        className,
      )}
    >
      <div className="flex items-center justify-between gap-2 text-[13px] font-medium text-muted-foreground">
        <Heading id={labelId} className="flex items-center gap-2 font-medium">
          {labelIcon}
          {label}
        </Heading>
        {labelSlot}
      </div>
      {loading ? (
        <Skeleton className="h-[30px] w-40" />
      ) : (
        <p
          className={cn(
            "tnum",
            variant === "card" ? "text-kpi" : "text-[24px] leading-8 font-semibold",
          )}
        >
          {value}
        </p>
      )}
      {sub && !loading && (
        <div className="tnum flex flex-wrap gap-3 text-small text-muted-foreground">{sub}</div>
      )}
      {children}
    </section>
  );
}
