import { useInfiniteQuery } from "@tanstack/react-query";
import { useEffect } from "react";
import { listSymbolsInfiniteOptions } from "@/api/generated/@tanstack/react-query.gen";

/** Every added Symbol for a picker: pages through the list instead of stopping at one page. */
export function useAllSymbols() {
  const query = useInfiniteQuery({
    ...listSymbolsInfiniteOptions({ query: { limit: 100 } }),
    initialPageParam: {},
    getNextPageParam: (page) => page.next_cursor,
  });
  const { hasNextPage, isFetchingNextPage, fetchNextPage } = query;
  useEffect(() => {
    if (hasNextPage && !isFetchingNextPage) void fetchNextPage();
  }, [hasNextPage, isFetchingNextPage, fetchNextPage]);
  return query.data?.pages.flatMap((page) => page.items) ?? [];
}
