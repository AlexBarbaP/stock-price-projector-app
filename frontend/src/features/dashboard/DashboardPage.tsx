import { Component, Suspense, useCallback, useState, type ReactNode } from "react";
import { QueryErrorResetBoundary } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { BackendStatus } from "@/features/system/BackendStatus";
import { PageHeader } from "@/features/shell/PageHeader";
import { dashboardTiles, type DashboardTile } from "./tiles";

function TileSkeleton({ title }: { title: string }) {
  return (
    <div aria-label={`Loading ${title}`} className="flex animate-pulse flex-col gap-3">
      <div className="h-8 w-1/2 rounded bg-muted" />
      <div className="h-4 w-3/4 rounded bg-muted" />
    </div>
  );
}

function FirstRun() {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Nothing to show yet</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-2 text-sm">
        <p>
          <Link
            to="/import"
            className="font-medium text-primary underline-offset-4 hover:underline"
          >
            Import
          </Link>{" "}
          your transactions from DEGIRO or IBKR, or{" "}
          <Link
            to="/wallet"
            className="font-medium text-primary underline-offset-4 hover:underline"
          >
            Add a transaction
          </Link>{" "}
          by hand.
        </p>
        <p>
          <Link
            to="/settings"
            className="font-medium text-primary underline-offset-4 hover:underline"
          >
            Settings
          </Link>
          : set your yearly target.
        </p>
      </CardContent>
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
      <div role="alert" className="flex items-center gap-3 text-sm text-destructive">
        <p>{this.props.title} could not be loaded.</p>
        <Button type="button" variant="outline" onClick={this.retry}>
          Retry
        </Button>
      </div>
    );
  }
}

function DashboardTileCard({
  tile: { id, title, component: Tile },
  onHasData,
}: {
  tile: DashboardTile;
  onHasData: (id: string, hasData: boolean) => void;
}) {
  const report = useCallback((hasData: boolean) => onHasData(id, hasData), [id, onHasData]);
  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
      </CardHeader>
      <CardContent>
        <QueryErrorResetBoundary>
          {({ reset }) => (
            <TileErrorBoundary title={title} onReset={reset}>
              <RetryOnMount reset={reset}>
                <Suspense fallback={<TileSkeleton title={title} />}>
                  <Tile onHasData={report} />
                </Suspense>
              </RetryOnMount>
            </TileErrorBoundary>
          )}
        </QueryErrorResetBoundary>
      </CardContent>
    </Card>
  );
}

export function DashboardPage() {
  const tiles = [...dashboardTiles].sort((a, b) => a.order - b.order);
  const [empty, setEmpty] = useState<Record<string, boolean>>({});
  const onHasData = useCallback(
    (id: string, hasData: boolean) => setEmpty((prev) => ({ ...prev, [id]: !hasData })),
    [],
  );
  const noData = tiles.length === 0 || tiles.every(({ id }) => empty[id] === true);
  return (
    <>
      <PageHeader title="Dashboard" />
      <div className="flex flex-col gap-6">
        {noData && <FirstRun />}
        {tiles.length > 0 && (
          <div className="grid grid-cols-3 gap-6">
            {tiles.map((tile) => (
              <DashboardTileCard key={tile.id} tile={tile} onHasData={onHasData} />
            ))}
          </div>
        )}
      </div>
      <div className="mt-8 flex items-center gap-2 text-xs text-muted-foreground">
        System status: <BackendStatus />
      </div>
    </>
  );
}
