import type { TransactionSource, TransactionType } from "@/api/generated";

/** The Transactions filters and page, kept in the URL search params of the Wallet. */
export type TransactionSearch = {
  symbol?: string;
  type?: TransactionType;
  source?: TransactionSource;
  from?: string;
  to?: string;
  cursor?: string;
  /** The cursors of the pages before this one, nearest last; "" is the first page. */
  prev?: string[];
};

/** How the Wallet changes its search: from the current value, so no change is lost. */
export type SearchUpdater = (update: (current: TransactionSearch) => TransactionSearch) => void;

export const TYPE_LABELS: Record<TransactionType, string> = {
  buy: "Buy",
  sell: "Sell",
  dividend: "Dividend",
  fee: "Fee",
};

export const SOURCE_LABELS: Record<TransactionSource, string> = {
  degiro_import: "DEGIRO import",
  ibkr_import: "IBKR import",
  manual: "Manual",
};

const text = (value: unknown) => (typeof value === "string" && value !== "" ? value : undefined);
const oneOf = <T extends string>(value: unknown, allowed: Record<T, string>) =>
  typeof value === "string" && value in allowed ? (value as T) : undefined;

/** Reads the Wallet's search params; anything that is not a known filter value is dropped. */
export function validateTransactionSearch(search: Record<string, unknown>): TransactionSearch {
  return {
    symbol: text(search.symbol),
    type: oneOf(search.type, TYPE_LABELS),
    source: oneOf(search.source, SOURCE_LABELS),
    from: text(search.from),
    to: text(search.to),
    cursor: text(search.cursor),
    prev:
      Array.isArray(search.prev) && search.prev.every((c) => typeof c === "string")
        ? (search.prev as string[])
        : undefined,
  };
}
