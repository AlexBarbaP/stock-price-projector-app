const euro = new Intl.NumberFormat("en-IE", {
  style: "currency",
  currency: "EUR",
  minimumFractionDigits: 2,
  maximumFractionDigits: 4,
});

/** Display only: the API sends the price as a decimal string in euro. */
export const formatPrice = (price: string) => euro.format(Number(price));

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
