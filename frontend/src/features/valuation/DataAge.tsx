import { ageLabel } from "@/components/DataAgeBadge";
import { cn } from "@/lib/utils";

/** How old the last close is, from the API's data age; warning style past `staleAfter`. */
export function DataAge({ seconds, staleAfter }: { seconds: number; staleAfter: number }) {
  const stale = seconds > staleAfter;
  return (
    <span
      data-testid="valuation-data-age"
      data-stale={stale}
      className={cn(
        "inline-flex w-fit items-center gap-1 rounded-md border px-2 py-0.5 text-xs font-medium",
        stale ? "border-amber-400 bg-amber-50 text-amber-900" : "text-muted-foreground",
      )}
    >
      {stale && <span>Stale</span>}
      <span>Last close {ageLabel(seconds)}</span>
    </span>
  );
}
