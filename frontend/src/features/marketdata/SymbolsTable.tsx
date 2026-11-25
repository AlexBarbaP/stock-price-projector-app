import { useInfiniteQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { useEffect, useRef, useState } from "react";
import type { LatestPriceView, QuoteRefreshView, SymbolView } from "@/api/generated";
import {
  listSymbolsInfiniteOptions,
  removeSymbolMutation,
} from "@/api/generated/@tanstack/react-query.gen";
import { DataAgeBadge } from "@/components/DataAgeBadge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { formatDateTime, formatPrice } from "@/lib/format";
import { problemDetail } from "@/lib/problem";
import { BACKFILL_LABELS } from "./format";
import { invalidateSymbols } from "./invalidate";
import { POLL_MS } from "./poll";

export type Refreshed = Record<string, QuoteRefreshView>;

function RemoveControl({ symbol }: { symbol: SymbolView }) {
  const queryClient = useQueryClient();
  const [confirming, setConfirming] = useState(false);
  const removeButton = useRef<HTMLButtonElement>(null);
  const cancelButton = useRef<HTMLButtonElement>(null);
  const wasConfirming = useRef(false);
  // Move focus with the swap of controls, so a keyboard user does not lose their place.
  useEffect(() => {
    if (confirming) cancelButton.current?.focus();
    else if (wasConfirming.current) removeButton.current?.focus();
    wasConfirming.current = confirming;
  }, [confirming]);
  const remove = useMutation({
    ...removeSymbolMutation(),
    onSuccess: () => invalidateSymbols(queryClient),
  });
  if (!confirming) {
    return (
      <Button
        ref={removeButton}
        variant="outline"
        className="h-8 px-3"
        aria-label={`Remove ${symbol.name}`}
        onClick={() => setConfirming(true)}
      >
        Remove
      </Button>
    );
  }
  return (
    <div className="flex flex-col items-end gap-2">
      <p className="text-xs">Remove {symbol.name}? Its stored prices are deleted too.</p>
      <div className="flex gap-2">
        <Button
          className="h-8 px-3"
          disabled={remove.isPending}
          onClick={() => remove.mutate({ path: { symbol_id: symbol.id } })}
        >
          Confirm remove
        </Button>
        <Button
          ref={cancelButton}
          variant="outline"
          className="h-8 px-3"
          onClick={() => {
            remove.reset();
            setConfirming(false);
          }}
        >
          Cancel
        </Button>
      </div>
      {remove.isError && (
        <p role="alert" className="text-xs text-destructive">
          {problemDetail(remove.error)}
        </p>
      )}
    </div>
  );
}

/** The refresh result may be older than a list refetch that landed after it: keep the newer. */
function newerPrice(
  refreshed: LatestPriceView | null | undefined,
  listed: LatestPriceView | null | undefined,
): LatestPriceView | null {
  if (!refreshed) return listed ?? null;
  if (!listed) return refreshed;
  return Date.parse(refreshed.as_of) >= Date.parse(listed.as_of) ? refreshed : listed;
}

function Row({ symbol, refreshed }: { symbol: SymbolView; refreshed?: QuoteRefreshView }) {
  const price = newerPrice(refreshed?.latest_price, symbol.latest_price);
  return (
    <tr className="border-b last:border-0">
      <td className="py-3 pr-4 font-medium">
        <Link
          to="/symbols/$symbolId"
          params={{ symbolId: symbol.id }}
          className="text-primary underline-offset-4 hover:underline"
        >
          {symbol.name}
        </Link>
      </td>
      <td className="py-3 pr-4">{symbol.isin}</td>
      <td className="py-3 pr-4">{symbol.exchange}</td>
      <td className="py-3 pr-4">{symbol.ticker}</td>
      <td className="py-3 pr-4 text-right tabular-nums">
        {price ? formatPrice(price.price) : "–"}
      </td>
      <td className="py-3 pr-4">
        <DataAgeBadge
          asOf={price?.as_of ?? null}
          dataAge={price?.data_age_seconds ?? null}
          stale={refreshed?.stale ?? false}
        />
      </td>
      <td className="py-3 pr-4">
        {BACKFILL_LABELS[symbol.backfill_state]}
        {symbol.backfill_state === "complete" && symbol.backfill_finished_at && (
          <span className="block text-xs text-muted-foreground">
            Finished {formatDateTime(symbol.backfill_finished_at)}
          </span>
        )}
      </td>
      <td className="py-3 text-right">
        <RemoveControl symbol={symbol} />
      </td>
    </tr>
  );
}

const HEADINGS = [
  "Name",
  "ISIN",
  "Exchange",
  "Ticker",
  "Last price",
  "Data age",
  "Backfill",
  "Actions",
] as const;

/** D04: the tracked Symbols, one list request however many there are. */
export function SymbolsTable({ refreshed }: { refreshed: Refreshed }) {
  const list = useInfiniteQuery({
    ...listSymbolsInfiniteOptions({ query: { limit: 100 } }),
    initialPageParam: {} as { query?: { cursor?: string } } | string | null,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
    // A new Symbol's history loads in the background: follow it until it is done.
    refetchInterval: (query) =>
      query.state.data?.pages.some((page) =>
        page.items.some(
          (s) => s.backfill_state === "pending" || s.backfill_state === "backfilling",
        ),
      )
        ? POLL_MS
        : false,
  });
  if (list.isPending) {
    return (
      <div aria-label="Loading symbols" role="group" className="flex flex-col gap-3">
        {[0, 1, 2].map((n) => (
          <Skeleton key={n} className="h-10 w-full" />
        ))}
      </div>
    );
  }
  if (list.isError) {
    return (
      <p role="alert" className="text-sm text-destructive">
        Could not load symbols.
      </p>
    );
  }
  const items = list.data.pages.flatMap((page) => page.items);
  if (items.length === 0) {
    return (
      <Card>
        <CardContent>
          <p className="text-sm text-muted-foreground">No symbols yet. Search above to add one.</p>
        </CardContent>
      </Card>
    );
  }
  return (
    <>
      <table className="w-full text-left text-sm">
        <thead>
          <tr className="border-b text-xs text-muted-foreground">
            {HEADINGS.map((heading, n) => (
              <th key={n} scope="col" className="pb-2 pr-4 font-medium">
                {heading}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {items.map((symbol) => (
            <Row key={symbol.id} symbol={symbol} refreshed={refreshed[symbol.id]} />
          ))}
        </tbody>
      </table>
      {list.hasNextPage && (
        <div className="mt-4 flex justify-center">
          <Button
            variant="outline"
            disabled={list.isFetchingNextPage}
            onClick={() => void list.fetchNextPage()}
          >
            Load more
          </Button>
        </div>
      )}
    </>
  );
}
