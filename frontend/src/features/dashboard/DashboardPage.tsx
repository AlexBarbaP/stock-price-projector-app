import {
  Component,
  Suspense,
  useCallback,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { QueryErrorResetBoundary, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Plus, Search, Upload, Wallet } from "lucide-react";
import {
  getWithdrawalPlanOptions,
  listHoldingsOptions,
} from "@/api/generated/@tanstack/react-query.gen";
import { EmptyState } from "@/components/EmptyState";
import { PageHeader } from "@/components/PageHeader";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { anyHeldStale, useRefreshQuotesOnOpen } from "@/features/wallet/useRefreshQuotesOnOpen";
import { formatDateTime } from "@/lib/format";
import { DashboardCard } from "./DashboardCard";
import { FreshnessContext, type DashboardFreshness } from "./freshness";
import { dashboardTiles, type DashboardTile, type TileSpan } from "./tiles";

/** Literal class names so Tailwind finds them. */
const SPAN: Record<TileSpan, string> = {
  4: "col-span-4",
  5: "col-span-5",
  7: "col-span-7",
  12: "col-span-12",
};

/** D02 first run: no transactions yet, so the tiles below show their own empty states. */
function FirstRun() {
  return (
    <Card className="col-span-12">
      <EmptyState
        icon={Wallet}
        title="No transactions yet"
        description="Import your history from DEGIRO or Interactive Brokers, or add a transaction by hand. Your holdings, value and labels appear here once there is something to show."
        actions={
          <>
            <Button asChild>
              <Link to="/import">
                <Upload aria-hidden="true" />
                Import from DEGIRO or IBKR
              </Link>
            </Button>
            <Button asChild variant="outline">
              <Link to="/wallet">
                <Plus aria-hidden="true" />
                Add a transaction
              </Link>
            </Button>
          </>
        }
      />
    </Card>
  );
}

/**
 * A fresh query error reset boundary counts as "not reset", which makes
 * suspense queries rethrow a cached error without refetching. Resetting once
 * before the tile first renders makes a remount retry the failed query.
 */
function RetryOnMount({ reset, children }: { reset: () => void; children: ReactNode }) {
  useState(reset);
  return children;
}

/**
 * Contains a failing tile so the rest of the Dashboard still renders. Retry
 * clears both the query error state (`onReset`) and this boundary.
 */
class TileErrorBoundary extends Component<
  { title: string; onReset: () => void; children: ReactNode },
  { failed: boolean }
> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  retry = () => {
    this.props.onReset();
    this.setState({ failed: false });
  };

  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <DashboardCard title={this.props.title}>
        <div role="alert" className="flex items-center gap-3 text-small text-status-error-text">
          <p>{this.props.title} could not be loaded.</p>
          <Button type="button" variant="outline" size="sm" onClick={this.retry}>
            Retry
          </Button>
        </div>
      </DashboardCard>
    );
  }
}

/** A skeleton's mark on the grid: counts one loading tile while it is mounted. */
function LoadingMark({
  onLoading,
  children,
}: {
  onLoading: (delta: 1 | -1) => void;
  children: ReactNode;
}) {
  useEffect(() => {
    onLoading(1);
    return () => onLoading(-1);
  }, [onLoading]);
  return children;
}

function TileSlot({
  tile: { title, span, component: Tile, skeleton: Skeleton },
  onLoading,
}: {
  tile: DashboardTile;
  onLoading: (delta: 1 | -1) => void;
}) {
  return (
    <div className={`${SPAN[span]} flex flex-col [&>*]:flex-1`}>
      <QueryErrorResetBoundary>
        {({ reset }) => (
          <TileErrorBoundary title={title} onReset={reset}>
            <RetryOnMount reset={reset}>
              <Suspense
                fallback={
                  <LoadingMark onLoading={onLoading}>
                    <Skeleton />
                  </LoadingMark>
                }
              >
                <Tile />
              </Suspense>
            </RetryOnMount>
          </TileErrorBoundary>
        )}
      </QueryErrorResetBoundary>
    </div>
  );
}

/**
 * Opening the Dashboard refreshes every quote once (the API skips providers inside the minimum
 * interval). What the API answers decides the stale warning and every tile's stale mark.
 */
function useFreshness() {
  const queryClient = useQueryClient();
  const holdingsKey = listHoldingsOptions().queryKey;
  const reload = useCallback(
    () => void queryClient.invalidateQueries({ queryKey: holdingsKey }),
    [queryClient, holdingsKey],
  );
  const refreshed = useRefreshQuotesOnOpen(reload);
  const holdings = useQuery(listHoldingsOptions()).data;
  const stale = holdings !== undefined && anyHeldStale(refreshed, holdings);
  const pricesAsOf = holdings?.prices_as_of ?? null;
  const value = useMemo<DashboardFreshness>(() => ({ stale, pricesAsOf }), [stale, pricesAsOf]);
  return { holdings, freshness: value };
}

export function DashboardPage() {
  const tiles = [...dashboardTiles].sort((a, b) => a.order - b.order);
  const { holdings, freshness } = useFreshness();
  // The plan keeps its own stale rule (prices_stale); the alert names it only when it is stale.
  const planStale = useQuery(getWithdrawalPlanOptions()).data?.prices_stale === true;
  const [loadingTiles, setLoadingTiles] = useState(0);
  const onLoading = useCallback((delta: 1 | -1) => setLoadingTiles((n) => n + delta), []);
  const firstRun = holdings !== undefined && holdings.rows.length === 0;
  return (
    <>
      <PageHeader
        title="Dashboard"
        meta="What to do this month, at a glance."
        actions={
          <Button asChild variant="outline">
            <Link to="/symbols">
              <Search aria-hidden="true" />
              Search symbols
            </Link>
          </Button>
        }
      />
      <FreshnessContext.Provider value={freshness}>
        <div className="flex flex-col gap-6">
          {freshness.stale && freshness.pricesAsOf && (
            <Alert tone="warning" title="Market data unavailable">
              {planStale ? "Values, labels and this month's plan" : "Values and labels"} use prices
              from {formatDateTime(freshness.pricesAsOf)}. They update when the provider is back.
            </Alert>
          )}
          <div
            className="grid grid-cols-12 gap-4"
            aria-busy={loadingTiles > 0 ? "true" : undefined}
          >
            {firstRun && <FirstRun />}
            {tiles.map((tile) => (
              <TileSlot key={tile.id} tile={tile} onLoading={onLoading} />
            ))}
          </div>
        </div>
      </FreshnessContext.Provider>
    </>
  );
}
