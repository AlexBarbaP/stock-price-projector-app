import { useMutation, useQuery } from "@tanstack/react-query";
import { useParams } from "@tanstack/react-router";
import { useEffect, useRef } from "react";
import { getSymbolOptions, refreshQuoteMutation } from "@/api/generated/@tanstack/react-query.gen";
import { Link } from "@tanstack/react-router";
import { DataAgeBadge } from "@/components/DataAgeBadge";
import { PageHeader } from "@/components/PageHeader";
import { Alert } from "@/components/ui/alert";
import { Skeleton } from "@/components/ui/skeleton";
import { formatInstantDate, formatInstantShortDate, formatPrice } from "@/lib/format";
import { problemDetail } from "@/lib/problem";
import { ValuationSection } from "@/features/valuation/ValuationSection";
import { BackfillingCard } from "./BackfillingCard";
import { exchangeText } from "./format";
import { POLL_MS } from "./poll";

function HeaderSkeleton() {
  return (
    <div role="group" aria-label="Loading symbol" className="flex flex-col gap-3">
      <Skeleton className="h-4 w-32" />
      <Skeleton className="h-8 w-80" />
      <Skeleton className="h-4 w-48" />
      <Skeleton className="h-10 w-64" />
      <Skeleton className="h-96 w-full" />
    </div>
  );
}

const symbolsCrumb = (
  <Link to="/symbols" className="underline">
    Symbols
  </Link>
);

/** D04 Symbol screen: the header, then the D08 valuation area with its one "Price and targets" chart. */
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

  if (symbol.isError) {
    return (
      <>
        <PageHeader title="Symbol" breadcrumb={[symbolsCrumb, "Symbol"]} />
        <Alert tone="error">{problemDetail(symbol.error)}</Alert>
      </>
    );
  }
  if (!symbol.data) return <HeaderSkeleton />;

  const s = symbol.data;
  const quote = refresh.data?.latest_price ?? s.latest_price;
  const stale = refresh.data?.stale ?? false;
  const complete = s.backfill_state === "complete";
  const backfilling = s.backfill_state === "pending" || s.backfill_state === "backfilling";

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        className="mb-0"
        title={s.name}
        breadcrumb={[symbolsCrumb, "Symbol"]}
        meta={
          <>
            <span className="font-mono text-xs">{s.isin}</span>
            <span aria-hidden="true">·</span>
            <span>
              {exchangeText(s.exchange_name, s.exchange)} · {s.ticker}
            </span>
            <span aria-hidden="true">·</span>
            <span>{s.currency}</span>
            <span aria-hidden="true">·</span>
            {quote ? (
              <>
                <b className="tnum text-base font-semibold text-foreground">
                  {formatPrice(quote.price)}
                </b>
                <span>(delayed)</span>
              </>
            ) : (
              <span>No price yet</span>
            )}
            <DataAgeBadge asOf={quote?.as_of ?? null} stale={stale} live />
          </>
        }
      />

      {stale && quote && (
        <Alert tone="warning" title="Market data unavailable">
          Showing prices from {formatInstantShortDate(quote.as_of)}. Targets, score and accuracy use
          the close of {formatInstantDate(quote.as_of)} and update when the provider is back.
        </Alert>
      )}

      {backfilling && (
        <Alert tone="info" title="Loading full price history…">
          Prices back to the fund's first trading day are loading in the background. The chart fills
          in when they are ready; you can leave this page.
        </Alert>
      )}
      {s.backfill_state === "failed" && (
        <Alert tone="error">The price history could not be loaded.</Alert>
      )}
      {refresh.isError && (
        <Alert tone="error">
          The latest price could not be refreshed. {problemDetail(refresh.error)}
        </Alert>
      )}
      {backfilling && <BackfillingCard firstTradingDate={s.first_trading_date} />}

      {(complete || backfilling) && <ValuationSection symbolId={symbolId} />}
    </div>
  );
}
