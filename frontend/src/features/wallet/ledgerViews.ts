import type { QueryClient } from "@tanstack/react-query";

const REFRESHED = [
  "listTransactions",
  "listHoldings",
  "getHolding",
  "getPerformance",
  "getBox3Estimate",
];

/** Invalidate every query made by one of the generated operations (matched on its `_id`). */
export function invalidateOperations(queryClient: QueryClient, operations: string[]) {
  return queryClient.invalidateQueries({
    predicate: ({ queryKey }) => {
      const head = queryKey[0];
      return (
        typeof head === "object" &&
        head !== null &&
        "_id" in head &&
        typeof head._id === "string" &&
        operations.includes(head._id)
      );
    },
  });
}

/** After the ledger changed: refetch the Transactions list, the holdings, one holding, the performance series and the Box 3 estimate. */
export function refreshLedgerViews(queryClient: QueryClient) {
  return invalidateOperations(queryClient, REFRESHED);
}
