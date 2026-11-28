import { AlertTriangle, Clock } from "lucide-react";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { formatDateTime, formatDateTimeWithYear, formatInstantShortDate } from "@/lib/format";
import { cn } from "@/lib/utils";

export type DataAgeBadgeProps = {
  /** When the price was taken (ISO 8601); null when there is no price. */
  asOf: string | null;
  /** The API says the data is stale (the provider failed or the quote is too old). */
  stale: boolean;
  /** Announce changes to screen readers (one screen header); off in lists and tables. */
  live?: boolean;
  /** Keyboard tab stop that opens the tooltip (default). Off in dense tables; the timestamp stays in the text for assistive tech. */
  focusable?: boolean;
};

const base =
  "tnum inline-flex h-6 w-fit shrink-0 items-center gap-1.5 whitespace-nowrap rounded-sm border px-2 text-xs font-medium [&_svg]:size-[13px] [&_svg]:shrink-0";
const FRESH = "border-border bg-muted text-muted-foreground";
const STALE = "border-status-warning-border bg-status-warning-subtle text-status-warning-text";

/**
 * D00 DataAgeBadge (bundle.css .ep-age): "Prices as of 21 nov, 18:35" with a clock on the muted
 * fill; "Stale: prices from 20 nov" with a triangle in the warning tone; the full timestamp in a
 * tooltip on hover and focus.
 * Presentation only: the API decides whether the data is stale.
 */
export function DataAgeBadge({ asOf, stale, live = false, focusable = true }: DataAgeBadgeProps) {
  const role = live ? "status" : undefined;
  if (asOf === null) {
    return (
      <span role={role} className="inline-flex">
        <span data-stale="false" className={cn(base, FRESH)}>
          No price yet
        </span>
      </span>
    );
  }
  return (
    <span role={role} className="inline-flex">
      <Tooltip>
        <TooltipTrigger asChild>
          <span
            data-stale={stale}
            tabIndex={focusable ? 0 : undefined}
            className={cn(base, stale ? STALE : FRESH)}
          >
            {stale ? (
              <AlertTriangle aria-hidden="true" data-icon="alert-triangle" />
            ) : (
              <Clock aria-hidden="true" data-icon="clock" />
            )}
            <span>
              {stale
                ? `Stale: prices from ${formatInstantShortDate(asOf)}`
                : `Prices as of ${formatDateTime(asOf)}`}
            </span>
            {!focusable && (
              <span className="sr-only">. Last quote stored {formatDateTimeWithYear(asOf)}</span>
            )}
          </span>
        </TooltipTrigger>
        <TooltipContent>Last quote stored {formatDateTimeWithYear(asOf)}</TooltipContent>
      </Tooltip>
    </span>
  );
}
