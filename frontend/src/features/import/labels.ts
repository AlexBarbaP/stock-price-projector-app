import type { ImportFormat } from "@/api/generated";

/** Display names of the formats the API detects. */
export const formatLabels: Record<ImportFormat, string> = {
  "degiro-transactions": "DEGIRO Transactions",
  "degiro-account": "DEGIRO Account statement",
  "ibkr-flex": "Interactive Brokers Flex",
};

export const STEPS = ["Upload", "Preview", "Match", "Duplicates", "Confirm"] as const;
export type Step = (typeof STEPS)[number];

export const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;

/** The `status` of a failed call's problem details, when it has one. */
export const problemStatus = (error: unknown): number | undefined => {
  const status = (error as { status?: unknown } | null)?.status;
  return typeof status === "number" ? status : undefined;
};

/** An import that expired or no longer exists (404 or 410 from any import call). */
export const isGone = (error: unknown): boolean => [404, 410].includes(problemStatus(error) ?? 0);
