import type { QueryClient } from "@tanstack/react-query";

/** Refetches every cached symbol list (the generated list keys carry `_id: "listSymbols"`). */
export function invalidateSymbols(queryClient: QueryClient) {
  return queryClient.invalidateQueries({
    predicate: ({ queryKey }) => {
      const head = queryKey[0];
      return (
        typeof head === "object" && head !== null && "_id" in head && head._id === "listSymbols"
      );
    },
  });
}
