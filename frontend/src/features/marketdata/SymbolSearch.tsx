import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Info, Plus, Search, X } from "lucide-react";
import { useRef, useState } from "react";
import type { ListingView } from "@/api/generated";
import { addSymbolMutation, searchSymbolsOptions } from "@/api/generated/@tanstack/react-query.gen";
import { EmptyState } from "@/components/EmptyState";
import { FormField } from "@/components/FormField";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { showToast } from "@/components/ui/sonner";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { problemDetail } from "@/lib/problem";
import { exchangeText } from "./format";
import { invalidateSymbols } from "./invalidate";
import { useDebouncedValue } from "./useDebouncedValue";

const MIN_QUERY = 2;
const DEBOUNCE_MS = 300;

const keyOf = (l: ListingView) => `${l.isin}|${l.exchange}|${l.ticker}`;

const ResultsHead = () => (
  <TableHeader>
    <TableRow>
      <TableHead className="w-[34%]">Fund</TableHead>
      <TableHead>Exchange</TableHead>
      <TableHead>Ticker</TableHead>
      <TableHead>Currency</TableHead>
      <TableHead align="right" className="w-[300px]">
        <span className="sr-only">Action</span>
      </TableHead>
    </TableRow>
  </TableHeader>
);

function Action({
  listing,
  adding,
  onAdd,
}: {
  listing: ListingView;
  adding: boolean;
  onAdd: () => void;
}) {
  if (listing.symbol_id !== null) {
    return (
      <Badge variant="success">
        <Check aria-hidden="true" />
        Added
      </Badge>
    );
  }
  const reasonId = `reason-${keyOf(listing)}`;
  return (
    <span className="inline-flex items-center justify-end">
      {listing.reason && (
        <span
          id={reasonId}
          className="mr-3 inline-flex items-center gap-1.5 text-xs whitespace-nowrap text-muted-foreground"
        >
          <Info aria-hidden="true" className="size-3.5" />
          {listing.reason}
        </span>
      )}
      <Button
        variant="outline"
        size="sm"
        disabled={!listing.can_add || adding}
        aria-label={`Add ${listing.name}, ${listing.exchange_name}, ${listing.currency}`}
        aria-describedby={listing.reason ? reasonId : undefined}
        onClick={onAdd}
      >
        <Plus aria-hidden="true" />
        Add
      </Button>
    </span>
  );
}

function ResultRow({
  listing,
  adding,
  onAdd,
}: {
  listing: ListingView;
  adding: boolean;
  onAdd: () => void;
}) {
  const refused = listing.symbol_id === null && !listing.can_add;
  return (
    <TableRow>
      <TableCell className="h-14 whitespace-normal">
        <span className="block font-medium">{listing.name}</span>
        <span className="block font-mono text-[11px] text-muted-foreground">{listing.isin}</span>
      </TableCell>
      <TableCell className="font-medium">
        {exchangeText(listing.exchange_name, listing.exchange)}
      </TableCell>
      <TableCell className="font-mono text-xs">{listing.ticker}</TableCell>
      <TableCell>
        <Badge variant={refused ? "error" : "outline"}>{listing.currency}</Badge>
      </TableCell>
      <TableCell align="right">
        <Action listing={listing} adding={adding} onAdd={onAdd} />
      </TableCell>
    </TableRow>
  );
}

/** Searching: the results frame with skeleton rows (Symbols-searching). */
function SearchingTable() {
  return (
    <Table title="Searching listings…" titleIsHeading={false} aria-busy="true">
      <ResultsHead />
      <TableBody>
        {[0, 1, 2, 3].map((n) => (
          <TableRow key={n}>
            <TableCell className="h-14">
              <Skeleton className="h-4 w-48" />
            </TableCell>
            <TableCell>
              <Skeleton className="h-4 w-24" />
            </TableCell>
            <TableCell>
              <Skeleton className="h-4 w-16" />
            </TableCell>
            <TableCell>
              <Skeleton className="h-5 w-10" />
            </TableCell>
            <TableCell align="right">
              <Skeleton className="ml-auto h-8 w-[72px]" />
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}

const dashed = "rounded-lg border border-dashed border-border";

/**
 * D04 / spec 14: the "Find a listing to add" card. Search the provider, add the exact listing. The
 * API says what can be added; `onAdded` hands the new Symbol's id to the page for its highlight.
 */
export function SymbolSearch({
  onAdded,
  initialQuery = "",
}: {
  onAdded?: (symbolId: string) => void;
  initialQuery?: string;
}) {
  const queryClient = useQueryClient();
  const input = useRef<HTMLInputElement>(null);
  const [text, setText] = useState(initialQuery);
  const q = useDebouncedValue(text.trim(), DEBOUNCE_MS);
  // The shown text decides at once when the field is emptied; the debounce only delays a request.
  const searching = q.length >= MIN_QUERY && text.trim().length >= MIN_QUERY;
  const results = useQuery({
    ...searchSymbolsOptions({ query: { q } }),
    enabled: searching,
    retry: false,
  });
  const add = useMutation({
    ...addSymbolMutation(),
    onSuccess: async (symbol) => {
      showToast({
        tone: "success",
        title: "Symbol added",
        description: `${symbol.name} · ${symbol.exchange_name} · ${symbol.currency}. Loading full price history in the background.`,
        closable: true,
      });
      onAdded?.(symbol.id);
      await invalidateSymbols(queryClient);
    },
  });

  const addListing = (listing: ListingView) =>
    add.mutate({
      body: { isin: listing.isin, exchange: listing.exchange, ticker: listing.ticker },
    });

  /** The listing being added right now, from the mutation itself. */
  const pending = add.isPending ? add.variables?.body : undefined;
  const addError = add.isError
    ? add.error.status === 409
      ? "This listing is already added."
      : problemDetail(add.error)
    : null;

  const clear = () => {
    setText("");
    add.reset();
    input.current?.focus();
  };

  return (
    <Card aria-label="Search listings" className="mb-6 gap-4 p-5">
      <FormField
        ref={input}
        label="Find a listing to add"
        hint="Add the exact listing you hold: the same fund can trade on several exchanges and in several currencies. Only EUR listings can be added."
        type="search"
        placeholder="Search by name, ticker or ISIN"
        prefix={<Search aria-hidden="true" className="size-4" />}
        className="[&_input::-webkit-search-cancel-button]:appearance-none"
        value={text}
        onChange={(event) => {
          setText(event.target.value);
          add.reset();
        }}
      />
      {addError && <Alert tone="error">{addError}</Alert>}
      {!searching && (
        <EmptyState
          icon={Search}
          title="Search to add a symbol"
          smallTitle
          description="Type a fund name, a ticker or an ISIN, for example “S&P 500” or “XS0000FAKE01”. Matching listings appear here."
          className={dashed}
        />
      )}
      {searching && results.isPending && !results.isError && <SearchingTable />}
      {searching && results.isError && <Alert tone="error">{problemDetail(results.error)}</Alert>}
      {searching && results.isSuccess && results.data.length === 0 && (
        <EmptyState
          icon={Search}
          title={`No listings found for “${q}”`}
          smallTitle
          description="Check the spelling, or try the ticker or part of the fund name instead. Only listings the market data provider knows can be added."
          actions={
            <Button variant="outline" size="sm" onClick={clear}>
              <X aria-hidden="true" />
              Clear search
            </Button>
          }
          className={dashed}
        />
      )}
      {searching && results.isSuccess && results.data.length > 0 && (
        <Table
          titleIsHeading={false}
          title={
            <>
              <b className="font-semibold">
                {results.data.length} {results.data.length === 1 ? "listing" : "listings"}
              </b>{" "}
              <span className="font-normal text-muted-foreground">
                for “{q}”. The same fund appears once per exchange.
              </span>
            </>
          }
        >
          <ResultsHead />
          <TableBody>
            {results.data.map((listing) => (
              <ResultRow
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
          </TableBody>
        </Table>
      )}
    </Card>
  );
}
