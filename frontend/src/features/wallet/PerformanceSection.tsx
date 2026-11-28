import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { lazy, Suspense, useState } from "react";
import type { HoldingsResponse, QuoteRefreshView } from "@/api/generated";
import { getPerformanceOptions } from "@/api/generated/@tanstack/react-query.gen";
import { DataAgeBadge } from "@/components/DataAgeBadge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { formatDate, formatMoney } from "@/lib/format";
import { useAllSymbols } from "./useAllSymbols";
import { anyHeldStale } from "./useRefreshQuotesOnOpen";

const PerformanceChart = lazy(() => import("./PerformanceChart"));
const TABLE_PAGE = 30;

function PerformanceTable({
  points,
}: {
  points: { date: string; value: string; net_invested: string }[];
}) {
  const [rows, setRows] = useState(TABLE_PAGE);
  const shown = Math.min(rows, points.length);
  // Newest first; "Show more" pages further back through the whole series.
  const recent = Array.from({ length: shown }, (_, i) => points[points.length - 1 - i]);
  return (
    <>
      <table className="w-full text-sm" aria-label="Performance, newest first">
        <thead>
          <tr className="border-b text-left">
            <th className="py-1">Date</th>
            <th className="py-1 text-right">Value</th>
            <th className="py-1 text-right">Net invested</th>
          </tr>
        </thead>
        <tbody>
          {recent.map((p) =>
            p ? (
              <tr key={p.date} className="border-b last:border-0">
                <td className="py-1">{formatDate(p.date)}</td>
                <td className="py-1 text-right tabular-nums">{formatMoney(p.value)}</td>
                <td className="py-1 text-right tabular-nums">{formatMoney(p.net_invested)}</td>
              </tr>
            ) : null,
          )}
        </tbody>
      </table>
      {shown < points.length && (
        <Button
          variant="outline"
          className="mt-2 self-center"
          onClick={() => setRows((n) => n + TABLE_PAGE)}
        >
          Show more
        </Button>
      )}
    </>
  );
}

/** D07: how the portfolio did over time, at the top of the Wallet. */
export function PerformanceSection({
  onAdd,
  holdings,
  refreshed,
}: {
  onAdd: () => void;
  holdings: HoldingsResponse | undefined;
  refreshed: QuoteRefreshView[] | undefined;
}) {
  const performance = useQuery(getPerformanceOptions());
  const symbols = useAllSymbols();
  const [table, setTable] = useState(false);
  const data = performance.data;
  const missing = (data?.missing_prices ?? []).map(
    (id) => symbols.find((s) => s.id === id)?.name ?? id,
  );

  return (
    <section aria-labelledby="performance-heading" className="mb-8">
      <div className="mb-3 flex items-center justify-between gap-4">
        <h2 id="performance-heading" className="text-lg font-semibold">
          Performance
        </h2>
        <div className="flex items-center gap-3">
          {data && data.points.length > 0 && (
            <>
              <DataAgeBadge
                asOf={data.prices_as_of}
                dataAge={data.data_age_seconds}
                stale={holdings !== undefined && anyHeldStale(refreshed, holdings)}
              />
              <Button variant="secondary" aria-pressed={table} onClick={() => setTable((v) => !v)}>
                Table view
              </Button>
            </>
          )}
        </div>
      </div>
      {performance.isPending && (
        <p className="text-sm text-muted-foreground">Loading performance…</p>
      )}
      {performance.isError && (
        <p role="alert" className="text-sm text-destructive">
          Could not load performance.
        </p>
      )}
      {data && data.points.length === 0 && (
        <Card>
          <CardContent>
            <p className="font-medium">No transactions yet</p>
            <p className="text-sm text-muted-foreground">
              <button type="button" className="text-primary underline" onClick={onAdd}>
                Add a transaction
              </button>{" "}
              by hand, or bring your history in with{" "}
              <Link to="/import" className="text-primary underline">
                Import
              </Link>
              .
            </p>
          </CardContent>
        </Card>
      )}
      {data && data.points.length > 0 && (
        <>
          {missing.length > 0 && (
            <p className="mb-2 text-sm text-status-warning-text">
              No price for {missing.join(", ")} on some days, so{" "}
              {missing.length === 1 ? "it adds" : "they add"} nothing to those days.
            </p>
          )}
          {table ? (
            <div className="flex flex-col">
              <PerformanceTable points={data.points} />
            </div>
          ) : (
            <Suspense fallback={<div className="h-80 w-full animate-pulse rounded-md bg-muted" />}>
              <PerformanceChart points={data.points} />
            </Suspense>
          )}
        </>
      )}
    </section>
  );
}
