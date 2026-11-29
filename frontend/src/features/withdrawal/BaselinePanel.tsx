import { useInfiniteQuery } from "@tanstack/react-query";
import { ChartNoAxesColumn } from "lucide-react";
import { lazy, Suspense, useState } from "react";
import type {
  BaselineYearResponse,
  MissingCloseReason,
  SymbolBaselineResponse,
} from "@/api/generated";
import { listWithdrawalBaselineInfiniteOptions } from "@/api/generated/@tanstack/react-query.gen";
import { AdviceNotice } from "@/components/AdviceNotice";
import { EmptyState } from "@/components/EmptyState";
import { KpiTile } from "@/components/KpiTile";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { SegmentedControl } from "@/components/ui/segmented-control";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableFooter,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { formatMoney, formatSignedMoney, formatSignedPercent } from "@/lib/format";
import { problemDetailOr } from "@/lib/problem";
import { signTone } from "@/lib/tone";
import { cn } from "@/lib/utils";
import { isYearInProgress, monthName, monthSpan } from "./text";

const BaselineChart = lazy(() => import("./BaselineChart"));

type Names = (symbolId: string) => string;
type View = "chart" | "table";

const VIEWS = [
  { value: "chart", label: "Chart" },
  { value: "table", label: "Show as table" },
] as const;

const MISSING_TEXT: Record<MissingCloseReason, string> = {
  "not-yet": "first trading day not reached yet",
  "no-close": "no close stored",
};

const DASH = "—";
const orDash = (value: string | null, format: (v: string) => string) =>
  value === null ? DASH : format(value);

/** "Jan–Nov": the months a year's comparison covers. */
const monthRange = (year: BaselineYearResponse) => monthSpan(year.first_month, year.last_month);

const hasComparison = (year: BaselineYearResponse) => year.status !== "no-comparison";

/** "2025 · full year", "2026 · Jan–Nov so far" (the design's caption). */
function caption(year: BaselineYearResponse, planYear: number): string {
  if (isYearInProgress(year.year, planYear)) return `${year.year} · ${monthRange(year)} so far`;
  const full = year.first_month === 1 && year.last_month === 12;
  return full ? `${year.year} · full year` : `${year.year} · ${monthRange(year)}`;
}

function subLine(year: BaselineYearResponse, planYear: number): string {
  if (!hasComparison(year)) return "no ETF had closes to compare";
  if (isYearInProgress(year.year, planYear)) return "partial year";
  const tone = signTone(year.totals.difference);
  if (tone === "text-gain") return "more than the baseline";
  if (tone === "text-loss") return "less than the baseline";
  return "same as the baseline";
}

/** WP-41: one figure per year: the difference against the baseline and its percent. */
function YearFigure({ year, planYear }: { year: BaselineYearResponse; planYear: number }) {
  const t = year.totals;
  const tone = signTone(t.difference);
  return (
    <KpiTile
      variant="figure"
      headingLevel={3}
      label={caption(year, planYear)}
      value={
        t.difference === null ? (
          DASH
        ) : (
          <>
            <span className={tone}>{formatSignedMoney(t.difference)}</span>{" "}
            {t.difference_percent !== null && (
              <span className={cn("text-base", tone)}>
                {formatSignedPercent(t.difference_percent)}
              </span>
            )}
          </>
        )
      }
      sub={<span>{subLine(year, planYear)}</span>}
    />
  );
}

/** WP-43 (decision 21: no year-level average price): proceeds actual and baseline, the difference. */
function YearsTable({ years, planYear }: { years: BaselineYearResponse[]; planYear: number }) {
  return (
    <Table aria-label="Baseline by year">
      <TableHeader>
        <TableRow>
          <TableHead>Year</TableHead>
          <TableHead align="right">
            Proceeds
            <br />
            actual · baseline
          </TableHead>
          <TableHead align="right">Difference</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {years.map((y) => (
          <TableRow key={y.year}>
            <TableCell>
              {y.year}
              {isYearInProgress(y.year, planYear) && (
                <Badge variant="secondary" className="ml-2">
                  {monthRange(y)}
                </Badge>
              )}
            </TableCell>
            {hasComparison(y) ? (
              <>
                <TableCell align="right">
                  {orDash(y.totals.actual_proceeds, formatMoney)}
                  {" · "}
                  <span className="text-muted-foreground">
                    {orDash(y.totals.baseline_proceeds, formatMoney)}
                  </span>
                </TableCell>
                <TableCell align="right">
                  <span className={signTone(y.totals.difference)}>
                    {orDash(y.totals.difference, formatSignedMoney)}
                    {y.totals.difference_percent !== null &&
                      ` ${formatSignedPercent(y.totals.difference_percent)}`}
                  </span>
                </TableCell>
              </>
            ) : (
              <>
                <TableCell align="right" className="text-muted-foreground">
                  No comparison
                </TableCell>
                <TableCell align="right">{DASH}</TableCell>
              </>
            )}
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}

const ROW_HEAD =
  "h-10 min-w-36 bg-transparent text-small font-medium whitespace-normal text-foreground";

/** "+€ 100,00 +2,6%": the difference and its percent in one cell, so the table fits its card. */
function DifferenceCell({
  difference,
  percent,
}: {
  difference: string | null;
  percent: string | null;
}) {
  return (
    <TableCell align="right" className={signTone(difference)}>
      {orDash(difference, formatSignedMoney)}
      {percent !== null && ` ${formatSignedPercent(percent)}`}
    </TableCell>
  );
}

function SymbolRow({ item, names }: { item: SymbolBaselineResponse; names: Names }) {
  return (
    <TableRow>
      <TableHead scope="row" className={ROW_HEAD}>
        {names(item.symbol_id)}
        {item.status === "no-closes" && (
          <div className="text-xs font-normal text-muted-foreground">
            No closes in this range, so no comparison
          </div>
        )}
      </TableHead>
      <TableCell align="right">
        {formatMoney(item.actual_average_price)}
        {" · "}
        <span className="text-muted-foreground">
          {orDash(item.baseline_average_price, formatMoney)}
        </span>
      </TableCell>
      <TableCell align="right">
        {formatMoney(item.actual_proceeds)}
        {" · "}
        <span className="text-muted-foreground">{orDash(item.baseline_proceeds, formatMoney)}</span>
      </TableCell>
      <DifferenceCell difference={item.difference} percent={item.difference_percent} />
    </TableRow>
  );
}

function Flagged({ year, names }: { year: BaselineYearResponse; names: Names }) {
  const flagged = year.symbols.filter((s) => s.missing_months.length > 0);
  if (flagged.length === 0) return null;
  return (
    <ul className="text-small text-status-warning-text">
      {flagged.map((s) => (
        <li key={s.symbol_id}>
          {names(s.symbol_id)}:{" "}
          {s.missing_months
            .map((m) => `${monthName(m.month)}: ${MISSING_TEXT[m.reason]}`)
            .join("; ")}
        </li>
      ))}
    </ul>
  );
}

/** Decision 21: the per-ETF figures stay, one block per year. */
function YearBlock({ year, names }: { year: BaselineYearResponse; names: Names }) {
  const t = year.totals;
  return (
    <div className="flex flex-col gap-2">
      <Table title={`${year.year} by ETF`} titleIsHeading={false}>
        <TableHeader>
          <TableRow>
            <TableHead>ETF</TableHead>
            <TableHead align="right">
              Avg sale price
              <br />
              actual · baseline
            </TableHead>
            <TableHead align="right">
              Proceeds
              <br />
              actual · baseline
            </TableHead>
            <TableHead align="right">Difference</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {year.symbols.map((s) => (
            <SymbolRow key={s.symbol_id} item={s} names={names} />
          ))}
        </TableBody>
        <TableFooter>
          <TableRow>
            <TableHead scope="row" className={cn(ROW_HEAD, "font-semibold")}>
              Total
            </TableHead>
            <TableCell />
            <TableCell align="right">
              {hasComparison(year) ? (
                <>
                  {orDash(t.actual_proceeds, formatMoney)}
                  {" · "}
                  <span className="text-muted-foreground">
                    {orDash(t.baseline_proceeds, formatMoney)}
                  </span>
                </>
              ) : (
                DASH
              )}
            </TableCell>
            <DifferenceCell difference={t.difference} percent={t.difference_percent} />
          </TableRow>
        </TableFooter>
      </Table>
      {year.symbols.some((s) => !t.compared_symbol_ids.includes(s.symbol_id)) && (
        <p className="text-small text-muted-foreground">
          Totals cover compared ETFs only; an ETF without closes is left out.
        </p>
      )}
      <Flagged year={year} names={names} />
    </div>
  );
}

/** WP-47: no sale in any year yet. */
function NoSales() {
  return (
    <EmptyState
      icon={ChartNoAxesColumn}
      headingLevel={3}
      smallTitle
      title="No sales yet"
      description="After your first recorded sale, this compares your average sale price and proceeds with selling the same total in equal monthly amounts at each month's first trading-day close. One row per year; the current year shows the months so far."
      actions={
        <Button asChild variant="outline">
          <a href="#months-heading">Go to this month&apos;s plan</a>
        </Button>
      }
      className="flex-1 justify-center"
    />
  );
}

/** D09: what you sold against the same euros sold in equal monthly parts. API figures only. */
export function BaselinePanel({ names, year }: { names: Names; year: number }) {
  const query = useInfiniteQuery({
    ...listWithdrawalBaselineInfiniteOptions(),
    // An empty page param (not null): the generated client treats null as an object.
    initialPageParam: {} as { query?: { cursor?: string } } | string | null,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
  });
  const [view, setView] = useState<View>("chart");
  const years = query.data?.pages.flatMap((page) => page.items) ?? [];
  const empty = query.isSuccess && years.length === 0;
  const currentYearEmpty = query.isSuccess && years.length > 0 && years[0].year !== year;
  return (
    <Card aria-labelledby="baseline-heading" className="col-span-12 gap-4 p-5 lg:col-span-7">
      <div className="flex items-center justify-between gap-3">
        <h3 id="baseline-heading" className="text-card-title">
          Baseline comparison
        </h3>
        <SegmentedControl
          aria-label="Baseline view"
          options={VIEWS}
          value={view}
          onValueChange={setView}
          disabled={years.length === 0}
        />
      </div>
      {!empty && (
        <p className="text-small text-muted-foreground">
          Your actual sales against selling the same total in equal monthly amounts, at each
          month&apos;s first trading-day close, from the same ETFs in the same proportions.
        </p>
      )}
      {query.isPending && (
        <div role="status" aria-label="Loading baseline comparison" className="flex flex-col gap-3">
          <Skeleton className="h-16 w-full" />
          <Skeleton className="h-56 w-full" />
        </div>
      )}
      {query.isError && (
        <Alert tone="error">
          {problemDetailOr(query.error, "Could not load the baseline comparison.")}
        </Alert>
      )}
      {empty && <NoSales />}
      {currentYearEmpty && (
        <p className="text-small">{year}: no sales yet, so there is nothing to compare.</p>
      )}
      {years.length > 0 && (
        <>
          <div className="flex flex-wrap gap-x-8 gap-y-3">
            {[...years].reverse().map((y) => (
              <YearFigure key={y.year} year={y} planYear={year} />
            ))}
          </div>
          {view === "chart" && (
            <figure className="flex flex-col gap-2">
              <Suspense fallback={<Skeleton className="h-64 w-full" />}>
                <BaselineChart years={years} currentYear={year} />
              </Suspense>
              <figcaption className="text-small text-muted-foreground">
                Difference in proceeds against the baseline. Hatched: year in progress.
              </figcaption>
            </figure>
          )}
          <YearsTable years={years} planYear={year} />
          <p className="text-small text-muted-foreground">
            Sales come from the wallet: recorded here, added by hand or imported. Dividends are left
            out of both sides.
          </p>
          {years.map((y) => (
            <YearBlock key={y.year} year={y} names={names} />
          ))}
          {query.hasNextPage && (
            <Button
              variant="outline"
              className="self-start"
              disabled={query.isFetchingNextPage}
              onClick={() => void query.fetchNextPage()}
            >
              Earlier years
            </Button>
          )}
        </>
      )}
      <AdviceNotice className="mt-auto" />
    </Card>
  );
}
