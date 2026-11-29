import type {
  ImportFormat,
  ImportPreviewResponse,
  ImportStep,
  MatchCountsResponse,
  RowKind,
} from "@/api/generated";

/** Display names of the formats the API detects. */
export const formatLabels: Record<ImportFormat, string> = {
  "degiro-transactions": "DEGIRO Transactions",
  "degiro-account": "DEGIRO Account statement",
  "ibkr-flex": "Interactive Brokers Flex",
};

/**
 * The "Supported exports" card: every format the backend accepts (Grill Decision 17), each with
 * the header columns its parser needs, as the broker writes them.
 */
export const SUPPORTED_EXPORTS: { format: ImportFormat; title: string; columns: string }[] = [
  {
    format: "degiro-transactions",
    title: "DEGIRO: Transactions",
    columns:
      "Date, Product, ISIN, Reference exchange, Quantity, Price, Local value, Transaction and/or third party fees EUR, Order ID",
  },
  {
    format: "degiro-account",
    title: "DEGIRO: Account statement",
    columns: "Date, Product, ISIN, Description, Change, Balance, Order ID",
  },
  {
    format: "ibkr-flex",
    title: "Interactive Brokers: Flex Query",
    columns:
      "TradeDate, Description, ISIN, ListingExchange, Buy/Sell, Quantity, TradePrice, CurrencyPrimary, IBCommission, TransactionID",
  },
];

export const kindLabels: Record<RowKind, string> = {
  buy: "Buy",
  sell: "Sell",
  fee: "Fee",
  dividend: "Dividend",
};

export const STEPS = ["Upload", "Preview", "Match", "Duplicates", "Confirm"] as const;

/** The step index each blocker's step stops at. */
const STEP_INDEX: Record<ImportStep, number> = { preview: 1, match: 2, duplicates: 3 };

/** The API's blockers that belong to this step. */
export const blockersAt = (preview: ImportPreviewResponse, step: number) =>
  preview.blockers.filter((b) => STEP_INDEX[b.step] === step);

/** Continue may leave a step when no blocker belongs to it or to an earlier step. */
export const canLeave = (preview: ImportPreviewResponse, step: number) =>
  preview.blockers.every((b) => STEP_INDEX[b.step] > step);

export const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;

/** "a, b and c": the design's list of columns or tasks. */
export function joinAnd(items: string[], last = " and "): string {
  if (items.length <= 1) return items.join("");
  return `${items.slice(0, -1).join(", ")}${last}${items[items.length - 1]}`;
}

/** The Match step's reason beside a disabled Continue, from the API's match counts. */
export function matchWhy(counts: MatchCountsResponse): string {
  const parts: string[] = [];
  if (counts.ambiguous > 0)
    parts.push(`choose a listing for ${plural(counts.ambiguous, "product", "products")}`);
  if (counts.missing > 0)
    parts.push(
      parts.length === 0
        ? `add a symbol for ${plural(counts.missing, "product", "products")}`
        : `add a symbol for ${counts.missing}`,
    );
  if (counts.non_eur > 0)
    parts.push(`remove ${plural(counts.non_eur, "non-EUR product", "non-EUR products")}`);
  if (parts.length === 0) return "Continue is disabled: fix the rows listed above.";
  return `Continue is disabled: ${joinAnd(parts, parts.length > 2 ? ", and " : " and ")}.`;
}

/** The Match error alert's body: what to do, for the kinds of product still unresolved. */
export function matchTodo(counts: MatchCountsResponse): string {
  const parts: string[] = [];
  if (counts.ambiguous > 0) parts.push("choose a listing");
  if (counts.missing > 0) parts.push("add the missing symbol");
  if (counts.non_eur > 0) parts.push("remove the non-EUR product from your file");
  const todo = joinAnd(parts, parts.length > 2 ? ", and " : " and ");
  return `${todo.charAt(0).toUpperCase()}${todo.slice(1)}. Nothing is imported until every product is matched.`;
}

/** The `status` of a failed call's problem details, when it has one. */
export const problemStatus = (error: unknown): number | undefined => {
  const status = (error as { status?: unknown } | null)?.status;
  return typeof status === "number" ? status : undefined;
};

/** An import that expired or no longer exists (404 or 410 from any import call). */
export const isGone = (error: unknown): boolean => [404, 410].includes(problemStatus(error) ?? 0);
