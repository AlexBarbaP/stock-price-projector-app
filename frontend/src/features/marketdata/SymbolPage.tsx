import { useMutation, useQuery } from "@tanstack/react-query";
import { useParams } from "@tanstack/react-router";
import { lazy, Suspense, useEffect, useRef } from "react";
import {
  getSymbolOptions,
  getSymbolPricesOptions,
  refreshQuoteMutation,
} from "@/api/generated/@tanstack/react-query.gen";
import { DataAgeBadge } from "@/components/DataAgeBadge";
import { formatDate, formatPrice } from "@/lib/format";
import { errorDetail } from "./format";

const PriceChart = lazy(() => import("./PriceChart"));
const POLL_MS = 3000;

/** D04 basic Symbol screen. Spec 08 adds valuation in the space below the chart. */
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
          {errorDetail(symbol.error)}
        </p>
      </div>
    );
  }
  if (!symbol.data) return <p className="text-sm text-muted-foreground">Loading…</p>;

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
          className="rounded-md border border-amber-400 bg-amber-50 p-3 text-sm text-amber-900"
        >
          Market data unavailable — showing prices from {formatDate(quote.as_of.slice(0, 10))}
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
      {prices.isError && (
        <p role="alert" className="text-sm text-destructive">
          {errorDetail(prices.error)}
        </p>
      )}
      {prices.data && (
        <Suspense fallback={<p className="text-sm text-muted-foreground">Loading chart…</p>}>
          <PriceChart dates={prices.data.dates} closes={prices.data.closes} name={s.name} />
        </Suspense>
      )}

      {/* Clear space for spec 08: period/window controls, comparison table, gauge. */}
      <div aria-hidden className="min-h-64" />
    </div>
  );
}
