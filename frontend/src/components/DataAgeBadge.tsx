import { cn } from "@/lib/utils";

export type DataAgeBadgeProps = {
  /** When the price was taken (ISO 8601); null when there is no price. */
  asOf: string | null;
  /** Age of the price in seconds, as the API computed it; null when there is no price. */
  dataAge: number | null;
  /** The provider failed, so this is the last stored price. */
  stale: boolean;
};

/** Presentation only: the API decides the age and whether the data is stale. */
function ageLabel(seconds: number): string {
  if (seconds < 60) return "just now";
  if (seconds < 3600) return `${Math.floor(seconds / 60)} min old`;
  if (seconds < 86_400) return `${Math.floor(seconds / 3600)} h old`;
  return `${Math.floor(seconds / 86_400)} d old`;
}

const dateLabel = (iso: string) =>
  new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });

const base =
  "inline-flex w-fit items-center gap-1 rounded-md border px-2 py-0.5 text-xs font-medium";

/** D04: how old a price is. Warning style when stale; "No price yet" when missing. */
export function DataAgeBadge({ asOf, dataAge, stale }: DataAgeBadgeProps) {
  if (asOf === null || dataAge === null) {
    return (
      <span role="status" data-stale="false" className={cn(base, "text-muted-foreground")}>
        No price yet
      </span>
    );
  }
  return (
    <span
      role="status"
      data-stale={stale}
      className={cn(
        base,
        stale ? "border-amber-400 bg-amber-50 text-amber-900" : "text-muted-foreground",
      )}
    >
      {stale && <span>Stale</span>}
      <span>{dateLabel(asOf)}</span>
      <span aria-hidden>·</span>
      <span>{ageLabel(dataAge)}</span>
    </span>
  );
}
