import { useMutation } from "@tanstack/react-query";
import { useEffect } from "react";
import { refreshAllQuotesMutation } from "@/api/generated/@tanstack/react-query.gen";

/**
 * Opening a screen that shows prices refreshes every quote once; the API skips providers inside
 * the minimum interval. `onRefreshed` (stable) reloads what the screen shows. Shared by the
 * Wallet and the Dashboard value tile.
 */
export function useRefreshQuotesOnOpen(onRefreshed: () => void) {
  const { mutate: refresh } = useMutation({
    ...refreshAllQuotesMutation(),
    onSuccess: () => onRefreshed(),
  });
  useEffect(() => refresh({}), [refresh]);
}
