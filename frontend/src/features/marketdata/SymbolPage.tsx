import { useMutation, useQuery } from "@tanstack/react-query";
import { useParams } from "@tanstack/react-router";
import { lazy, Suspense, useEffect, useRef } from "react";
import {
  getSymbolOptions,
  getSymbolPricesOptions,
  refreshQuoteMutation,
} from "@/api/generated/@tanstack/react-query.gen";
import { DataAgeBadge } from "@/components/DataAgeBadge";
import { Skeleton } from "@/components/ui/skeleton";
import { formatInstantDate, formatPrice } from "@/lib/format";
import { problemDetail } from "@/lib/problem";
import { ValuationSection } from "@/features/valuation/ValuationSection";

import { POLL_MS } from "./poll";

const loadChart = () => import("./PriceChart");
const PriceChart = lazy(loadChart);

function ChartSkeleton() {
  return (
    <div role="group" aria-label="Loading chart">
      <Skeleton className="h-96 w-full" />
    </div>
  );
}

function HeaderSkeleton() {
  return (
    <div role="group" aria-label="Loading symbol" className="flex flex-col gap-3">
      <Skeleton className="h-8 w-80" />
      <Skeleton className="h-4 w-48" />
      <Skeleton className="h-10 w-64" />
      <ChartSkeleton />
    </div>
  );
}

/** D04 Symbol screen with the D08 valuation section below the price chart. */
export function SymbolPage() {
  const { symbolId } = useParams({ from: "/authenticated/symbols/$symbolId" });
  const path = { symbol_id: symbolId };
  const symbol = useQuery({
    ...getSymbolOptions({ path }),
    refetchInterval: (query) => {
      const state = query.state.data?.backfill_state;
      return state === "pending" || state === "backfilling" ? POLL_MS : false;
    },
  });
  // Start fetching the chart code now: it overlaps the symbol and price requests.
  useEffect(() => {
    void loadChart();
  }, []);
  const refresh = useMutation(refreshQuoteMutation());
  const refreshed = useRef<string | null>(null);
  const { mutate } = refresh;
  useEffect(() => {
    if (refreshed.current === symbolId) return;
    refreshed.current = symbolId;
    mutate({ path: { symbol_id: symbolId } });
  }, [symbolId, mutate]);

  const complete = symbol.data?.backfill_state === "complete";
  const prices = useQuery({
    ...getSymbolPricesOptions({ path }),
    enabled: complete,
  });

  if (symbol.isError) {
    return (
      <div>
        <h1 className="text-2xl font-semibold">Symbol</h1>
        <p role="alert" className="mt-4 text-sm text-destructive">
          {problemDetail(symbol.error)}
        </p>
      </div>
    );
  }
  if (!symbol.data) return <HeaderSkeleton />;

  const s = symbol.data;
  const quote = refresh.data?.latest_price ?? s.latest_price;
  const stale = refresh.data?.stale ?? false;
  const backfilling = s.backfill_state === "pending" || s.backfill_state === "backfilling";

  return (
    <div className="flex flex-col gap-6">
      <header className="flex flex-col gap-2">
        <h1 className="text-2xl font-semibold">{s.name}</h1>
        <p className="text-sm text-muted-foreground">
          {s.isin} · {s.exchange} · {s.ticker}
        </p>
        <p className="flex items-center gap-3">
          {quote ? (
            <span className="text-3xl font-semibold tabular-nums">
              {formatPrice(quote.price)} <span className="text-sm font-normal">(delayed)</span>
            </span>
          ) : (
            <span className="text-sm text-muted-foreground">No price yet</span>
          )}
          <DataAgeBadge
            asOf={quote?.as_of ?? null}
            dataAge={quote?.data_age_seconds ?? null}
            stale={stale}
            live
          />
        </p>
      </header>

      {stale && quote && (
        <p
          role="alert"
          className="rounded-md border border-status-warning-border bg-status-warning-subtle p-3 text-sm text-status-warning-text"
        >
          Market data unavailable — showing prices from {formatInstantDate(quote.as_of)}
        </p>
      )}

      {backfilling && (
        <p role="status" className="text-sm text-muted-foreground">
          Loading full price history…
        </p>
      )}
      {s.backfill_state === "failed" && (
        <p role="alert" className="text-sm text-destructive">
          The price history could not be loaded.
        </p>
      )}
      {refresh.isError && (
        <p role="alert" className="text-sm text-destructive">
          The latest price could not be refreshed. {problemDetail(refresh.error)}
        </p>
      )}
      {prices.isError && (
        <p role="alert" className="text-sm text-destructive">
          {problemDetail(prices.error)}
        </p>
      )}
      {complete && prices.isPending && <ChartSkeleton />}
      {prices.data && (
        <Suspense fallback={<ChartSkeleton />}>
          <PriceChart dates={prices.data.dates} closes={prices.data.closes} name={s.name} />
        </Suspense>
      )}

      {complete && <ValuationSection symbolId={symbolId} stale={stale} />}
    </div>
  );
}
