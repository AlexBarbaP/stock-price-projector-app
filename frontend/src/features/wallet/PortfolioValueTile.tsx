import { useSuspenseQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { useCallback, useEffect } from "react";
import { listHoldingsOptions } from "@/api/generated/@tanstack/react-query.gen";
import { DataAgeBadge } from "@/components/DataAgeBadge";
import type { TileProps } from "@/features/dashboard/tiles";
import { formatMoney, formatSignedMoney, formatSignedPercent } from "@/lib/format";
import { anyHeldStale, useRefreshQuotesOnOpen } from "./useRefreshQuotesOnOpen";

const linkClass = "font-medium text-primary underline-offset-4 hover:underline";

/** Links to Import and Add sit on the Dashboard's first-run card, so the tile names only the state. */
function NoHoldings() {
  return <p className="text-sm text-muted-foreground">No holdings yet.</p>;
}

/** D02: the portfolio value, unrealized gain and price age. Every figure is the API's, formatted. */
export function PortfolioValueTile({ onHasData }: TileProps) {
  const { data: holdings, refetch } = useSuspenseQuery(listHoldingsOptions());
  const reload = useCallback(() => void refetch(), [refetch]);
  const refreshed = useRefreshQuotesOnOpen(reload);
  const hasData = holdings.rows.length > 0;
  useEffect(() => onHasData(hasData), [onHasData, hasData]);

  if (!hasData) return <NoHoldings />;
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
        <p className="text-status-warning-text">
          This total does not include Symbols without a price.
        </p>
      )}
      <DataAgeBadge
        asOf={holdings.prices_as_of}
        dataAge={holdings.data_age_seconds}
        stale={anyHeldStale(refreshed, holdings)}
      />
      <Link to="/wallet" className={linkClass}>
        Open Wallet
      </Link>
    </div>
  );
}
