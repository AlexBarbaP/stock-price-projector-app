import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import type { ListingView } from "@/api/generated";
import { addSymbolMutation, searchSymbolsOptions } from "@/api/generated/@tanstack/react-query.gen";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { errorDetail } from "./format";
import { invalidateSymbols } from "./invalidate";
import { useDebouncedValue } from "./useDebouncedValue";

const MIN_QUERY = 2;
const DEBOUNCE_MS = 300;

const keyOf = (l: ListingView) => `${l.isin}|${l.exchange}|${l.ticker}`;

function Listing({
  listing,
  added,
  adding,
  onAdd,
}: {
  listing: ListingView;
  added: boolean;
  adding: boolean;
  onAdd: () => void;
}) {
  const tracked = added || listing.symbol_id !== null;
  const reasonId = `reason-${keyOf(listing)}`;
  return (
    <li className="flex items-center justify-between gap-4 rounded-md border bg-card p-3 text-sm">
      <div className="min-w-0">
        <p className="font-medium">{listing.name}</p>
        <p className="text-xs text-muted-foreground">
          {listing.isin} · {listing.exchange} · {listing.ticker} · {listing.currency}
        </p>
        {!tracked && listing.reason && (
          <p id={reasonId} className="mt-1 text-xs text-muted-foreground">
            {listing.reason}
          </p>
        )}
      </div>
      <Button
        variant="outline"
        disabled={tracked || !listing.can_add || adding}
        aria-label={
          tracked ? undefined : `Add ${listing.name} on ${listing.exchange} (${listing.ticker})`
        }
        aria-describedby={!tracked && listing.reason ? reasonId : undefined}
        onClick={onAdd}
      >
        {tracked ? "Added" : "Add"}
      </Button>
    </li>
  );
}

/** D04: search the provider and add the exact listing. The API says what can be added. */
export function SymbolSearch() {
  const queryClient = useQueryClient();
  const [text, setText] = useState("");
  const q = useDebouncedValue(text.trim(), DEBOUNCE_MS);
  const searching = q.length >= MIN_QUERY;
  const results = useQuery({
    ...searchSymbolsOptions({ query: { q } }),
    enabled: searching,
    retry: false,
  });
  const [added, setAdded] = useState<string[]>([]);
  const [confirmation, setConfirmation] = useState<string | null>(null);
  const [pending, setPending] = useState<string | null>(null);
  const add = useMutation({
    ...addSymbolMutation(),
    onSuccess: async (symbol, variables) => {
      setAdded((prev) => [
        ...prev,
        `${variables.body.isin}|${variables.body.exchange}|${variables.body.ticker}`,
      ]);
      setConfirmation(`Added ${symbol.name} (${symbol.exchange}, ${symbol.ticker}).`);
      await invalidateSymbols(queryClient);
    },
    onSettled: () => setPending(null),
  });

  const addListing = (listing: ListingView) => {
    setPending(keyOf(listing));
    setConfirmation(null);
    add.mutate({
      body: { isin: listing.isin, exchange: listing.exchange, ticker: listing.ticker },
    });
  };

  const addError = add.isError
    ? add.error.status === 409
      ? "This listing is already added."
      : errorDetail(add.error)
    : null;

  return (
    <section aria-label="Search symbols" className="mb-8 flex flex-col gap-3">
      <Input
        type="search"
        aria-label="Search by name, ticker or ISIN"
        placeholder="Search by name, ticker or ISIN"
        value={text}
        onChange={(event) => setText(event.target.value)}
      />
      {confirmation && (
        <p
          role="status"
          aria-label="Symbol added"
          className="rounded-md border border-emerald-300 bg-emerald-50 p-3 text-sm text-emerald-900"
        >
          {confirmation}
        </p>
      )}
      {addError && (
        <p role="alert" className="text-sm text-destructive">
          {addError}
        </p>
      )}
      {searching && results.isFetching && (
        <p className="text-sm text-muted-foreground">Searching…</p>
      )}
      {searching && results.isError && (
        <p role="alert" className="text-sm text-destructive">
          {errorDetail(results.error)}
        </p>
      )}
      {searching && results.isSuccess && results.data.length === 0 && (
        <p className="text-sm text-muted-foreground">No listings found for “{q}”.</p>
      )}
      {searching && results.isSuccess && results.data.length > 0 && (
        <ul aria-label="Search results" className="flex flex-col gap-2">
          {results.data.map((listing) => (
            <Listing
              key={keyOf(listing)}
              listing={listing}
              added={added.includes(keyOf(listing))}
              adding={pending === keyOf(listing)}
              onAdd={() => addListing(listing)}
            />
          ))}
        </ul>
      )}
    </section>
  );
}
