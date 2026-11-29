import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { refreshAllQuotesMutation } from "@/api/generated/@tanstack/react-query.gen";
import { DataAgeBadge } from "@/components/DataAgeBadge";
import { PageHeader } from "@/components/PageHeader";
import { invalidateSymbols } from "./invalidate";
import { SymbolSearch } from "./SymbolSearch";
import { SymbolsTable, useAddedSymbols, type Refreshed } from "./SymbolsTable";

/** D04: the tracked Symbols and the search that adds a listing. */
export function SymbolsPage({ initialQuery }: { initialQuery?: string }) {
  const [refreshed, setRefreshed] = useState<Refreshed>({});
  const [justAdded, setJustAdded] = useState<string | null>(null);
  const queryClient = useQueryClient();
  const list = useAddedSymbols();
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

  // The API works out the oldest price time over every added Symbol; the first page carries it.
  const pricesAsOf = list.data?.pages[0]?.prices_as_of ?? null;

  return (
    <>
      <PageHeader
        title="Symbols"
        meta={
          pricesAsOf && (
            <DataAgeBadge
              asOf={pricesAsOf}
              stale={Object.values(refreshed).some((view) => view.stale)}
            />
          )
        }
      />
      <SymbolSearch onAdded={setJustAdded} initialQuery={initialQuery} />
      <SymbolsTable list={list} refreshed={refreshed} justAdded={justAdded} />
    </>
  );
}
