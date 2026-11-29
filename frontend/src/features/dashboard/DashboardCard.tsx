import { useId, type ReactNode } from "react";
import { Card } from "@/components/ui/card";
import { cn } from "@/lib/utils";

/** The one link style of the Dashboard tiles (D02 `a`): 13px, primary, underlined at rest. */
export const tileLinkClass = "text-small text-primary underline underline-offset-2";

/** A bordered row pinned to the foot of a tile (design `margin-top: auto; border-top`). */
export const tileFooterClass =
  "mt-auto flex flex-wrap items-center justify-between gap-2 border-t border-border pt-2 text-small text-muted-foreground";

type DashboardCardProps = {
  /** The tile's name; the h2 and the region's accessible name. */
  title: string;
  /** Muted text after the title in the same heading: "· nov 2026". */
  titleNote?: string;
  /** Right of the title row: a link, a caption, the count pill. */
  aside?: ReactNode;
  /** label: the 13px muted KPI label; heading: the 14px semibold card title. */
  variant?: "label" | "heading";
  /** Skeleton form: a busy region named "Loading {title}". */
  loading?: boolean;
  className?: string;
  children?: ReactNode;
};

/**
 * A Dashboard tile that is not a KpiTile (D02 `.ep-card` with 20px padding): the title row with a
 * right slot, then the body. KpiTile covers the three figure tiles; this covers the lists.
 */
export function DashboardCard({
  title,
  titleNote,
  aside,
  variant = "heading",
  loading = false,
  className,
  children,
}: DashboardCardProps) {
  const titleId = useId();
  return (
    <Card
      aria-labelledby={loading ? undefined : titleId}
      aria-label={loading ? `Loading ${title}` : undefined}
      aria-busy={loading ? "true" : undefined}
      className={cn("gap-3 p-5", className)}
    >
      <div
        className={cn(
          "flex justify-between gap-2",
          variant === "label"
            ? "items-center text-[13px] font-medium text-muted-foreground"
            : "items-baseline",
        )}
      >
        <h2 id={titleId} className={variant === "label" ? "font-medium" : "text-card-title"}>
          {title}
          {titleNote && (
            <>
              {" "}
              <span className="font-normal text-muted-foreground">{titleNote}</span>
            </>
          )}
        </h2>
        {aside}
      </div>
      {children}
    </Card>
  );
}
