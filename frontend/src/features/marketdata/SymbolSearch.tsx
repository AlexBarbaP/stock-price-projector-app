import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import type { ListingView } from "@/api/generated";
import { addSymbolMutation, searchSymbolsOptions } from "@/api/generated/@tanstack/react-query.gen";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { problemDetail } from "@/lib/problem";
import { invalidateSymbols } from "./invalidate";
import { useDebouncedValue } from "./useDebouncedValue";

const MIN_QUERY = 2;
const DEBOUNCE_MS = 300;

const keyOf = (l: ListingView) => `${l.isin}|${l.exchange}|${l.ticker}`;

function Listing({
  listing,
  adding,
  onAdd,
}: {
  listing: ListingView;
  adding: boolean;
  onAdd: () => void;
}) {
  const tracked = listing.symbol_id !== null;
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
  const [confirmation, setConfirmation] = useState<string | null>(null);
  const add = useMutation({
    ...addSymbolMutation(),
    onSuccess: async (symbol) => {
      setConfirmation(`Added ${symbol.name} (${symbol.exchange}, ${symbol.ticker}).`);
      await invalidateSymbols(queryClient);
    },
  });

  const addListing = (listing: ListingView) => {
    setConfirmation(null);
    add.mutate({
      body: { isin: listing.isin, exchange: listing.exchange, ticker: listing.ticker },
    });
  };

  /** The listing being added right now, from the mutation itself. */
  const pending = add.isPending ? add.variables?.body : undefined;
  const addError = add.isError
    ? add.error.status === 409
      ? "This listing is already added."
      : problemDetail(add.error)
    : null;

  return (
    <section aria-label="Search symbols" className="mb-8 flex flex-col gap-3">
      <Input
        type="search"
        aria-label="Search by name, ticker or ISIN"
        placeholder="Search by name, ticker or ISIN"
        value={text}
        onChange={(event) => {
          setText(event.target.value);
          add.reset();
          setConfirmation(null);
        }}
      />
      {confirmation && (
        <p
          role="status"
          className="rounded-md border border-status-success-border bg-status-success-subtle p-3 text-sm text-status-success-text"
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
          {problemDetail(results.error)}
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
              adding={
                pending?.isin === listing.isin &&
                pending.exchange === listing.exchange &&
                pending.ticker === listing.ticker
              }
              onAdd={() => addListing(listing)}
            />
          ))}
        </ul>
      )}
    </section>
  );
}
