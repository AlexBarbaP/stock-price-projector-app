import { Component, Suspense, useCallback, useState, type ReactNode } from "react";
import { Link } from "@tanstack/react-router";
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
          your transactions from DEGIRO or IBKR, or add one by hand.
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

/** Contains a failing tile so the rest of the Dashboard still renders. */
class TileErrorBoundary extends Component<
  { title: string; children: ReactNode },
  { failed: boolean }
> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <p role="alert" className="text-sm text-destructive">
        {this.props.title} could not be loaded.
      </p>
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
        <TileErrorBoundary title={title}>
          <Suspense fallback={<TileSkeleton title={title} />}>
            <Tile onHasData={report} />
          </Suspense>
        </TileErrorBoundary>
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
      {noData && <FirstRun />}
      {tiles.length > 0 && (
        <div className="grid grid-cols-3 gap-6">
          {tiles.map((tile) => (
            <DashboardTileCard key={tile.id} tile={tile} onHasData={onHasData} />
          ))}
        </div>
      )}
      <div className="mt-8 flex items-center gap-2 text-xs text-muted-foreground">
        System status: <BackendStatus />
      </div>
    </>
  );
}
