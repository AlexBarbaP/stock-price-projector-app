import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { refreshAllQuotesMutation } from "@/api/generated/@tanstack/react-query.gen";
import { PageHeader } from "@/features/shell/PageHeader";
import { invalidateSymbols } from "./invalidate";
import { SymbolSearch } from "./SymbolSearch";
import { SymbolsTable, type Refreshed } from "./SymbolsTable";

/** D04: the tracked Symbols and the search that adds a listing. */
export function SymbolsPage() {
  const [refreshed, setRefreshed] = useState<Refreshed>({});
  const queryClient = useQueryClient();
  const { mutate: refresh } = useMutation({
    ...refreshAllQuotesMutation(),
    // The list is the only source of prices; the refresh result only says which are stale.
    onSuccess: (views) => {
      setRefreshed(Object.fromEntries(views.map((v) => [v.symbol_id, v])));
      void invalidateSymbols(queryClient);
    },
  });
  // Opening the page refreshes every quote; the API skips providers inside the minimum interval.
  // A ref guards against the second effect run of React's dev double mount.
  const asked = useRef(false);
  useEffect(() => {
    if (asked.current) return;
    asked.current = true;
    refresh({});
  }, [refresh]);

  return (
    <>
      <PageHeader
        title="Symbols"
        description="The ETF listings you track. Only EUR listings can be added."
      />
      <SymbolSearch />
      <SymbolsTable refreshed={refreshed} />
    </>
  );
}
