import { useInfiniteQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { AlertTriangle, ChevronUp, Clock, Search } from "lucide-react";
import { useState } from "react";
import type { QuoteRefreshView, SymbolView } from "@/api/generated";
import {
  listSymbolsInfiniteOptions,
  removeSymbolMutation,
} from "@/api/generated/@tanstack/react-query.gen";
import { EmptyState } from "@/components/EmptyState";
import { LoadMoreButton } from "@/components/LoadMoreButton";
import { Alert } from "@/components/ui/alert";
import { ConfirmDialog } from "@/components/ui/alert-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { formatDateTime, formatPrice } from "@/lib/format";
import { problemDetail } from "@/lib/problem";
import { exchangeText } from "./format";
import { invalidateSymbols } from "./invalidate";
import { POLL_MS } from "./poll";

export type Refreshed = Record<string, QuoteRefreshView>;

function RemoveControl({ symbol }: { symbol: SymbolView }) {
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);
  const remove = useMutation({
    ...removeSymbolMutation(),
    onSuccess: async () => {
      setOpen(false);
      await invalidateSymbols(queryClient);
    },
  });
  return (
    <>
      <Button
        variant="outline"
        size="sm"
        aria-label={`Remove ${symbol.name}`}
        onClick={() => setOpen(true)}
      >
        Remove
      </Button>
      <ConfirmDialog
        open={open}
        onOpenChange={(next) => {
          if (!next) remove.reset();
          setOpen(next);
        }}
        title={`Remove ${symbol.name}?`}
        description="Its stored prices are deleted too."
        confirmLabel="Confirm remove"
        pending={remove.isPending}
        pendingLabel="Removing…"
        onConfirm={() => remove.mutate({ path: { symbol_id: symbol.id } })}
      >
        {remove.isError && <Alert tone="error">{problemDetail(remove.error)}</Alert>}
      </ConfirmDialog>
    </>
  );
}

/** Only while the history loads (info) or when it failed (error); a complete one shows nothing. */
function BackfillBadge({ state }: { state: SymbolView["backfill_state"] }) {
  if (state === "pending" || state === "backfilling") {
    return (
      <Badge variant="info">
        <Clock aria-hidden="true" />
        Backfilling history
      </Badge>
    );
  }
  if (state === "failed") {
    return (
      <Badge variant="error">
        <AlertTriangle aria-hidden="true" />
        History failed
      </Badge>
    );
  }
  return null;
}

function Row({
  symbol,
  refreshed,
  current,
}: {
  symbol: SymbolView;
  refreshed?: QuoteRefreshView;
  current: boolean;
}) {
  const price = symbol.latest_price;
  return (
    <TableRow emphasis={current ? "current" : undefined}>
      <TableCell className="h-14">
        <Link
          to="/symbols/$symbolId"
          params={{ symbolId: symbol.id }}
          className="block font-medium text-foreground hover:underline"
        >
          {symbol.name}
        </Link>
        <span className="block font-mono text-[11px] text-muted-foreground">{symbol.isin}</span>
      </TableCell>
      <TableCell className="font-medium">
        {exchangeText(symbol.exchange_name, symbol.exchange)}
      </TableCell>
      <TableCell className="font-mono text-xs">{symbol.ticker}</TableCell>
      <TableCell align="right">{price ? formatPrice(price.price) : "–"}</TableCell>
      <TableCell align="right">
        <span className="inline-flex items-center justify-end gap-2">
          {price ? formatDateTime(price.as_of) : "–"}
          {refreshed?.stale && (
            <Badge variant="warning">
              <AlertTriangle aria-hidden="true" />
              Stale
            </Badge>
          )}
          <BackfillBadge state={symbol.backfill_state} />
        </span>
      </TableCell>
      <TableCell align="right">
        <RemoveControl symbol={symbol} />
      </TableCell>
    </TableRow>
  );
}

/** One Added-symbols card: the title bar, then whatever the list is doing. */
function AddedCard({ children }: { children: React.ReactNode }) {
  return (
    <Card aria-label="Added symbols" className="overflow-hidden">
      {children}
    </Card>
  );
}

const SortedNote = () => <span className="text-small text-muted-foreground">Sorted by name</span>;

/** The tracked Symbols, one list request however many there are; shared by the page header. */
export function useAddedSymbols() {
  return useInfiniteQuery({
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
}

/** D04: the tracked Symbols. */
export function SymbolsTable({
  list,
  refreshed,
  justAdded,
}: {
  list: ReturnType<typeof useAddedSymbols>;
  refreshed: Refreshed;
  /** The Symbol added a moment ago; its row is highlighted. */
  justAdded?: string | null;
}) {
  if (list.isPending) {
    return (
      <div aria-label="Loading symbols" role="group">
        <Table title="Added symbols" aria-busy="true">
          <TableBody>
            {[0, 1, 2].map((n) => (
              <TableRow key={n}>
                <TableCell className="h-14">
                  <Skeleton className="h-4 w-full" />
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
    );
  }
  if (list.isError) {
    return (
      <AddedCard>
        <div className="p-4">
          <Alert tone="error">Could not load symbols.</Alert>
        </div>
      </AddedCard>
    );
  }
  const items = list.data.pages.flatMap((page) => page.items);
  if (items.length === 0) {
    return (
      <AddedCard>
        <EmptyState
          icon={Search}
          title="No symbols yet"
          description="Search above to add one."
          headingLevel={2}
        />
      </AddedCard>
    );
  }
  return (
    <>
      <Table title="Added symbols" actions={<SortedNote />}>
        <TableHeader>
          <TableRow>
            <TableHead className="w-[34%]" aria-sort="ascending">
              <span className="inline-flex items-center gap-1">
                Symbol
                <ChevronUp aria-hidden="true" className="size-3.5" />
              </span>
            </TableHead>
            <TableHead>Exchange</TableHead>
            <TableHead>Ticker</TableHead>
            <TableHead align="right">Last price</TableHead>
            <TableHead align="right">As of</TableHead>
            <TableHead align="right">
              <span className="sr-only">Actions</span>
            </TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {items.map((symbol) => (
            <Row
              key={symbol.id}
              symbol={symbol}
              refreshed={refreshed[symbol.id]}
              current={symbol.id === justAdded}
            />
          ))}
        </TableBody>
      </Table>
      {list.hasNextPage && (
        <LoadMoreButton
          className="mt-4"
          loading={list.isFetchingNextPage}
          onClick={() => void list.fetchNextPage()}
        />
      )}
    </>
  );
}
