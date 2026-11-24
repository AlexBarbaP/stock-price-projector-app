export const BACKFILL_LABELS = {
  pending: "Pending",
  backfilling: "Backfilling history",
  complete: "Complete",
  failed: "Failed",
} as const;

/** The problem-details message of a failed call, or a generic one. */
export function errorDetail(error: unknown): string {
  const detail = (error as { detail?: unknown } | null)?.detail;
  return typeof detail === "string" && detail !== "" ? detail : "Something went wrong. Try again.";
}
