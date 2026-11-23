import { Suspense } from "react";
import { Link } from "@tanstack/react-router";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { BackendStatus } from "@/features/system/BackendStatus";
import { PageHeader } from "@/features/shell/PageHeader";
import { dashboardTiles } from "./tiles";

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

export function DashboardPage() {
  const tiles = [...dashboardTiles].sort((a, b) => a.order - b.order);
  return (
    <>
      <PageHeader title="Dashboard" />
      {tiles.length === 0 ? (
        <FirstRun />
      ) : (
        <div className="grid grid-cols-3 gap-6">
          {tiles.map(({ id, title, component: Tile }) => (
            <Card key={id}>
              <CardHeader>
                <CardTitle>{title}</CardTitle>
              </CardHeader>
              <CardContent>
                <Suspense fallback={<TileSkeleton title={title} />}>
                  <Tile />
                </Suspense>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
      <div className="mt-8 flex items-center gap-2 text-xs text-muted-foreground">
        System status: <BackendStatus />
      </div>
    </>
  );
}
