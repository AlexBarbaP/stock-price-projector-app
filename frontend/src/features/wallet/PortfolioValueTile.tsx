import { useSuspenseQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { useCallback, useEffect } from "react";
import type { HoldingsResponse } from "@/api/generated";
import { listHoldingsOptions } from "@/api/generated/@tanstack/react-query.gen";
import { DataAgeBadge } from "@/components/DataAgeBadge";
import type { TileProps } from "@/features/dashboard/tiles";
import { formatMoney, formatSignedMoney, formatSignedPercent } from "@/lib/format";
import { anyHeldStale, useRefreshQuotesOnOpen } from "./useRefreshQuotesOnOpen";

const linkClass = "font-medium text-primary underline-offset-4 hover:underline";

/** The age the API gave the row whose price is the oldest one (`prices_as_of`). */
function oldestPriceAge(holdings: HoldingsResponse): number | null {
  const row = holdings.rows.find((r) => r.price_as_of === holdings.prices_as_of);
  return row?.data_age_seconds ?? null;
}

function FirstRun() {
  return (
    <div className="flex flex-col gap-2 text-sm">
      <p className="text-muted-foreground">No transactions yet.</p>
      <Link to="/import" className={linkClass}>
        Import from DEGIRO or IBKR
      </Link>
      <Link to="/wallet" className={linkClass}>
        Add a transaction
      </Link>
    </div>
  );
}

/** D02: the portfolio value, unrealized gain and price age. Every figure is the API's, formatted. */
export function PortfolioValueTile({ onHasData }: TileProps) {
  const { data: holdings, refetch } = useSuspenseQuery(listHoldingsOptions());
  const reload = useCallback(() => void refetch(), [refetch]);
  const refreshed = useRefreshQuotesOnOpen(reload);
  const hasData = holdings.rows.length > 0;
  useEffect(() => onHasData(hasData), [onHasData, hasData]);

  if (!hasData) return <FirstRun />;
  const { totals } = holdings;
  return (
    <div className="flex flex-col gap-3 text-sm">
      <p className="text-2xl font-semibold tabular-nums">{formatMoney(totals.current_value)}</p>
      <p className="tabular-nums">
        <span className="text-muted-foreground">Unrealized </span>
        {totals.unrealized_gain === null ? "–" : formatSignedMoney(totals.unrealized_gain)}
        {totals.unrealized_gain_pct !== null && (
          <>
            {" "}
            <span>{formatSignedPercent(totals.unrealized_gain_pct)}</span>
          </>
        )}
      </p>
      {holdings.incomplete && (
        <p className="text-amber-900">This total does not include Symbols without a price.</p>
      )}
      <DataAgeBadge
        asOf={holdings.prices_as_of}
        dataAge={oldestPriceAge(holdings)}
        stale={anyHeldStale(refreshed, holdings)}
      />
      <Link to="/wallet" className={linkClass}>
        Open Wallet
      </Link>
    </div>
  );
}
