import { cn } from "@/lib/utils";

/** Presentation only: the API decides the age and whether the data is stale. */
function ageLabel(seconds: number): string {
  if (seconds < 60) return "just now";
  if (seconds < 3600) return `${Math.floor(seconds / 60)} min old`;
  if (seconds < 86_400) return `${Math.floor(seconds / 3600)} h old`;
  return `${Math.floor(seconds / 86_400)} d old`;
}

/** How old the last close is, from the API's data age; warning style when the API flags the data stale. */
export function DataAge({ seconds, stale }: { seconds: number; stale: boolean }) {
  return (
    <span
      data-testid="valuation-data-age"
      data-stale={stale}
      className={cn(
        "inline-flex w-fit items-center gap-1 rounded-md border px-2 py-0.5 text-xs font-medium",
        stale
          ? "border-status-warning-border bg-status-warning-subtle text-status-warning-text"
          : "text-muted-foreground",
      )}
    >
      {stale && <span>Stale</span>}
      <span>Last close {ageLabel(seconds)}</span>
    </span>
  );
}
