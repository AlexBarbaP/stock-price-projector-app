import { useQuery } from "@tanstack/react-query";
import { ChevronDown, ChevronUp, LineChart, Table2 } from "lucide-react";
import { lazy, Suspense, useState } from "react";
import type { HoldingsResponse, PerformancePointResponse, QuoteRefreshView } from "@/api/generated";
import { getPerformanceOptions } from "@/api/generated/@tanstack/react-query.gen";
import { DataAgeBadge } from "@/components/DataAgeBadge";
import { EmptyState } from "@/components/EmptyState";
import { KpiTile } from "@/components/KpiTile";
import { LoadMoreButton } from "@/components/LoadMoreButton";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { SegmentedControl } from "@/components/ui/segmented-control";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { formatDate, formatMoney, formatSignedMoney, formatSignedPercent } from "@/lib/format";
import { signTone } from "@/lib/tone";
import type { Period } from "./PerformanceChart";
import { useAllSymbols } from "./useAllSymbols";
import { anyHeldStale } from "./useRefreshQuotesOnOpen";

const PerformanceChart = lazy(() => import("./PerformanceChart"));
const TABLE_PAGE = 10;

const PERIODS = [
  { value: "6M", label: "6M" },
  { value: "1Y", label: "1Y" },
  { value: "3Y", label: "3Y" },
  { value: "max", label: "Max" },
] as const;

function PerformanceTable({ points }: { points: PerformancePointResponse[] }) {
  const [rows, setRows] = useState(TABLE_PAGE);
  const [newestFirst, setNewestFirst] = useState(true);
  const shown = Math.min(rows, points.length);
  // Display order only; Load more pages further back (or forward) through the whole series.
  const listed = Array.from({ length: shown }, (_, i) =>
    newestFirst ? points[points.length - 1 - i] : points[i],
  );
  const SortIcon = newestFirst ? ChevronDown : ChevronUp;
  return (
    <div className="mt-4 border-t border-border">
      <Table
        bare
        below={
          shown < points.length && (
            <LoadMoreButton
              loading={false}
              onClick={() => setRows((n) => n + TABLE_PAGE)}
              className="border-t border-border py-2"
            />
          )
        }
      >
        <caption className="sr-only">
          Portfolio value and net invested per day in euro, {newestFirst ? "newest" : "oldest"}{" "}
          first. Weekends and holidays carry the last close forward.
        </caption>
        <TableHeader>
          <TableRow>
            <TableHead className="pl-5" aria-sort={newestFirst ? "descending" : "ascending"}>
              <button
                type="button"
                onClick={() => {
                  setNewestFirst((v) => !v);
                  setRows(TABLE_PAGE);
                }}
                className="inline-flex items-center gap-1 font-medium"
              >
                Date
                <SortIcon aria-hidden="true" className="size-3.5" />
              </button>
            </TableHead>
            <TableHead align="right">Portfolio value</TableHead>
            <TableHead align="right" className="pr-5">
              Net invested
            </TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {listed.map((p) =>
            p ? (
              <TableRow key={p.date}>
                <TableCell className="pl-5">
                  {formatDate(p.date)}
                  {p.carried_forward && (
                    <span className="ml-2 text-caption text-muted-foreground">carried forward</span>
                  )}
                </TableCell>
                <TableCell align="right">{formatMoney(p.value)}</TableCell>
                <TableCell align="right" className="pr-5">
                  {formatMoney(p.net_invested)}
                </TableCell>
              </TableRow>
            ) : null,
          )}
        </TableBody>
      </Table>
    </div>
  );
}

const Mark = ({ children }: { children: React.ReactNode }) => (
  <svg width="22" height="10" viewBox="0 0 22 10" aria-hidden="true">
    {children}
  </svg>
);

/** The three figures of the last day; they are also the legend and stay in both views. */
function Figures({ last }: { last: PerformancePointResponse }) {
  const tone = signTone(last.difference);
  const mark =
    tone === "text-loss"
      ? "var(--loss)"
      : tone === "text-gain"
        ? "var(--gain)"
        : "var(--muted-foreground)";
  return (
    <div className="mx-5 mt-4 grid grid-cols-3 border-t border-border">
      <KpiTile
        variant="figure"
        headingLevel={3}
        className="py-3 pr-4"
        label="Portfolio value"
        labelIcon={
          <Mark>
            <line x1="0" y1="5" x2="22" y2="5" stroke="var(--chart-1)" strokeWidth="2.25" />
          </Mark>
        }
        value={formatMoney(last.value)}
        sub={`on ${formatDate(last.date)}`}
      />
      <KpiTile
        variant="figure"
        headingLevel={3}
        className="border-l border-border px-4 py-3"
        label="Net invested"
        labelIcon={
          <Mark>
            <path d="M0,8 H8 V2 H22" fill="none" stroke="var(--foreground)" strokeWidth="1.75" />
          </Mark>
        }
        value={formatMoney(last.net_invested)}
        sub="Buys minus sales, fees included"
      />
      <KpiTile
        variant="figure"
        headingLevel={3}
        className="border-l border-border px-4 py-3"
        label="Difference"
        labelIcon={
          <Mark>
            <rect
              x="1"
              y="0"
              width="20"
              height="10"
              rx="2"
              fill={mark}
              fillOpacity=".18"
              stroke={mark}
            />
          </Mark>
        }
        value={<span className={tone}>{formatSignedMoney(last.difference)}</span>}
        sub={
          last.difference_pct === null
            ? undefined
            : `${formatSignedPercent(last.difference_pct, 2)} on net invested`
        }
      />
    </div>
  );
}

/** D07 Wallet-loading: the card with its title, the buttons, the figures and the chart as skeletons. */
export function PerformanceSkeleton() {
  const tile = (label: number, value: number, first: boolean) => (
    <div className={first ? "py-3 pr-4" : "border-l border-border px-4 py-3"}>
      <Skeleton className="h-3.5" style={{ width: label }} />
      <Skeleton className="mt-2 h-[30px]" style={{ width: value }} />
    </div>
  );
  return (
    <Card aria-busy="true" aria-label="Performance loading">
      <CardHeader
        className="items-start"
        actions={
          <>
            <Skeleton className="h-6 w-[170px]" />
            <Skeleton className="h-[34px] w-[176px]" />
            <Skeleton className="h-8 w-[120px]" />
          </>
        }
      >
        <CardTitle>Performance</CardTitle>
        <Skeleton className="mt-1.5 h-3.5 w-[280px]" />
      </CardHeader>
      <div className="mx-5 mt-4 grid grid-cols-3 border-t border-border">
        {tile(110, 150, true)}
        {tile(90, 140, false)}
        {tile(80, 160, false)}
      </div>
      <div className="flex flex-col gap-3 px-5 pt-2 pb-5">
        <Skeleton className="h-[280px] w-full" />
        <Skeleton className="h-8 w-full" />
      </div>
    </Card>
  );
}

/** D07: how the portfolio did over time, at the top of the Wallet. */
export function PerformanceSection({
  holdings,
  refreshed,
}: {
  holdings: HoldingsResponse | undefined;
  refreshed: QuoteRefreshView[] | undefined;
}) {
  const performance = useQuery(getPerformanceOptions());
  const symbols = useAllSymbols();
  const [table, setTable] = useState(false);
  const [period, setPeriod] = useState<Period>("max");
  // Bumped on every press of a period button: pressing the pressed one restores its zoom.
  const [zoomKey, setZoomKey] = useState(0);
  const data = performance.data;
  const first = data?.points[0];
  const last = data?.points.at(-1);
  const missing = (data?.missing_prices ?? []).map(
    (id) => symbols.find((s) => s.id === id)?.name ?? id,
  );

  if (performance.isPending) return <PerformanceSkeleton />;
  const ToggleIcon = table ? LineChart : Table2;
  return (
    <Card aria-labelledby="performance-heading">
      <CardHeader
        className="items-start"
        actions={
          data &&
          first &&
          last && (
            <>
              <DataAgeBadge
                asOf={data.prices_as_of}
                stale={holdings !== undefined && anyHeldStale(refreshed, holdings)}
              />
              <span className="contents" onClickCapture={() => setZoomKey((k) => k + 1)}>
                <SegmentedControl
                  aria-label="Period"
                  options={PERIODS}
                  value={period}
                  onValueChange={setPeriod}
                />
              </span>
              <Button
                variant="ghost"
                size="sm"
                aria-pressed={table}
                onClick={() => setTable((v) => !v)}
              >
                <ToggleIcon aria-hidden="true" />
                {table ? "Show as chart" : "Show as table"}
              </Button>
            </>
          )
        }
      >
        <CardTitle id="performance-heading">Performance</CardTitle>
        {first && last && (
          <CardDescription>
            Daily, {formatDate(first.date)} to {formatDate(last.date)}. Net invested is buys minus
            sales.
          </CardDescription>
        )}
      </CardHeader>
      {performance.isError && (
        <div className="px-5 pt-4 pb-5">
          <Alert tone="error">Could not load performance.</Alert>
        </div>
      )}
      {data && !last && (
        // Undrawn (W15): the Wallet has holdings but the API has no day to draw.
        <EmptyState
          compact
          headingLevel={3}
          title="Nothing to chart yet"
          description="The chart starts at your first buy."
        />
      )}
      {first && last && (
        <>
          {missing.length > 0 && (
            <div className="px-5 pt-3">
              <Alert tone="warning">
                No price for {missing.join(", ")} on some days, so{" "}
                {missing.length === 1 ? "it adds" : "they add"} nothing to those days.
              </Alert>
            </div>
          )}
          <Figures last={last} />
          {table ? (
            <PerformanceTable points={data.points} />
          ) : (
            <div className="px-5 pt-3 pb-4">
              <Suspense fallback={<Skeleton className="h-[348px] w-full" />}>
                <PerformanceChart points={data.points} period={period} zoomKey={zoomKey} />
              </Suspense>
            </div>
          )}
        </>
      )}
    </Card>
  );
}
