import { useSuspenseQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { listHoldingsOptions } from "@/api/generated/@tanstack/react-query.gen";
import { DataAgeBadge } from "@/components/DataAgeBadge";
import { KpiTile } from "@/components/KpiTile";
import { Skeleton } from "@/components/ui/skeleton";
import { DashboardCard, tileFooterClass, tileLinkClass } from "@/features/dashboard/DashboardCard";
import { useDashboardFreshness } from "@/features/dashboard/freshness";
import { formatMoney, formatSignedMoney, formatSignedPercent } from "@/lib/format";
import { cn } from "@/lib/utils";

/** Gain in green, loss in red; the sign in the text carries the direction too. */
const toneOf = (amount: string) => (amount.startsWith("-") ? "text-loss" : "text-gain");

/** D02 loading: the title row and the shapes of the figure, the gain line and the foot. */
export function PortfolioValueSkeleton() {
  return (
    <DashboardCard
      title="Portfolio value"
      variant="label"
      loading
      aside={<Skeleton className="h-[22px] w-[150px]" />}
    >
      <Skeleton className="h-[30px] w-[70%]" />
      <Skeleton className="h-4 w-[55%]" />
      <Skeleton className="mt-auto h-4 w-[35%]" />
    </DashboardCard>
  );
}

/** D02: the portfolio value, unrealized gain, ETF count and price age. Every figure is the API's, formatted. */
export function PortfolioValueTile() {
  const { data: holdings } = useSuspenseQuery(listHoldingsOptions());
  const { stale } = useDashboardFreshness();

  if (holdings.rows.length === 0) {
    return (
      <KpiTile
        label="Portfolio value"
        value={
          <span className="text-muted-foreground">
            {formatMoney(holdings.totals.current_value)}
          </span>
        }
        sub={<span>No holdings yet.</span>}
      />
    );
  }
  const { totals } = holdings;
  const gain = totals.unrealized_gain;
  return (
    <KpiTile
      label="Portfolio value"
      labelSlot={<DataAgeBadge asOf={holdings.prices_as_of} stale={stale} />}
      value={formatMoney(totals.current_value)}
      sub={
        <>
          <span className={cn("tnum", toneOf(gain))}>{formatSignedMoney(gain)}</span>
          {totals.unrealized_gain_pct !== null && (
            <span className={cn("tnum", toneOf(totals.unrealized_gain_pct))}>
              {formatSignedPercent(totals.unrealized_gain_pct)}
            </span>
          )}
          <span>unrealized</span>
          {holdings.incomplete && (
            <span className="w-full text-status-warning-text">
              This total does not include Symbols without a price.
            </span>
          )}
        </>
      }
    >
      <div className={tileFooterClass}>
        <span>
          {holdings.held_count} {holdings.held_count === 1 ? "ETF" : "ETFs"}
        </span>
        <Link to="/wallet" className={tileLinkClass}>
          View wallet
        </Link>
      </div>
    </KpiTile>
  );
}
