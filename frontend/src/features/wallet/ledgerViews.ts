import type { QueryClient } from "@tanstack/react-query";

const REFRESHED = ["listTransactions", "listHoldings", "getHolding"];

/** After the ledger changed: refetch the Transactions list, the holdings and one holding. */
export function refreshLedgerViews(queryClient: QueryClient) {
  return queryClient.invalidateQueries({
    predicate: ({ queryKey }) => {
      const head = queryKey[0];
      return (
        typeof head === "object" &&
        head !== null &&
        "_id" in head &&
        typeof head._id === "string" &&
        REFRESHED.includes(head._id)
      );
    },
  });
}
