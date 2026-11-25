import { useMutation } from "@tanstack/react-query";
import { useEffect } from "react";
import type { HoldingsResponse, QuoteRefreshView } from "@/api/generated";
import { refreshAllQuotesMutation } from "@/api/generated/@tanstack/react-query.gen";

/**
 * Opening a screen that shows prices refreshes every quote once; the API skips providers inside
 * the minimum interval. `onRefreshed` (stable) reloads what the screen shows. Shared by the
 * Wallet and the Dashboard value tile. Returns the API's answer (`stale` per Symbol) or undefined
 * until it arrives.
 */
export function useRefreshQuotesOnOpen(onRefreshed: () => void): QuoteRefreshView[] | undefined {
  const { mutate: refresh, data } = useMutation({
    ...refreshAllQuotesMutation(),
    onSuccess: () => onRefreshed(),
  });
  useEffect(() => refresh({}), [refresh]);
  return data;
}

/**
 * True when the API flagged a Symbol held today as stale. "Held" is the API's own holdings row
 * with shares left; a Symbol already sold keeps its row but not its warning. Selects only.
 */
export function anyHeldStale(
  refreshed: QuoteRefreshView[] | undefined,
  holdings: HoldingsResponse,
): boolean {
  const held = new Set(holdings.rows.filter((r) => /[1-9]/.test(r.shares)).map((r) => r.symbol_id));
  return refreshed?.some((q) => q.stale && held.has(q.symbol_id)) ?? false;
}
