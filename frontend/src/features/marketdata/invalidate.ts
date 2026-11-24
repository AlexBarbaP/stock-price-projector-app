import type { QueryClient } from "@tanstack/react-query";

const SYMBOL_QUERIES = ["listSymbols", "searchSymbols"];

/**
 * Refetches every cached symbol list and search (the generated keys carry `_id`), so a search
 * result's `symbol_id` and `can_add` follow an add or a remove.
 */
export function invalidateSymbols(queryClient: QueryClient) {
  return queryClient.invalidateQueries({
    predicate: ({ queryKey }) => {
      const head = queryKey[0];
      return (
        typeof head === "object" &&
        head !== null &&
        "_id" in head &&
        typeof head._id === "string" &&
        SYMBOL_QUERIES.includes(head._id)
      );
    },
  });
}
