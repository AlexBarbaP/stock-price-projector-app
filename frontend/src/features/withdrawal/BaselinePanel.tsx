import { AdviceNotice } from "@/components/AdviceNotice";
import { useInfiniteQuery } from "@tanstack/react-query";
import { lazy, Suspense, useState } from "react";
import type {
  BaselineYearResponse,
  MissingCloseReason,
  SymbolBaselineResponse,
} from "@/api/generated";
import { listWithdrawalBaselineInfiniteOptions } from "@/api/generated/@tanstack/react-query.gen";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { formatMoney, formatPrice, formatSignedMoney, formatSignedPercent } from "@/lib/format";
import { problemDetailOr } from "@/lib/problem";
import { monthName } from "./text";

const BaselineChart = lazy(() => import("./BaselineChart"));

type Names = (symbolId: string) => string;

const MISSING_TEXT: Record<MissingCloseReason, string> = {
  "not-yet": "first trading day not reached yet",
  "no-close": "no close stored",
};

const dash = "—";
const orDash = (value: string | null, format: (v: string) => string) =>
  value === null ? dash : format(value);

function SymbolRow({ item, names }: { item: SymbolBaselineResponse; names: Names }) {
  return (
    <tr className="border-b align-top">
      <th scope="row" className="py-1 pr-3 text-left font-medium">
        {names(item.symbol_id)}
        {item.status === "no-closes" && (
          <div className="text-xs font-normal text-muted-foreground">
            No closes in this range, so no comparison
          </div>
        )}
      </th>
      <td className="py-1 pr-3 text-right tabular-nums">
        {formatPrice(item.actual_average_price)}
      </td>
      <td className="py-1 pr-3 text-right tabular-nums">
        {orDash(item.baseline_average_price, formatPrice)}
      </td>
      <td className="py-1 pr-3 text-right tabular-nums">{formatMoney(item.actual_proceeds)}</td>
      <td className="py-1 pr-3 text-right tabular-nums">
        {orDash(item.baseline_proceeds, formatMoney)}
      </td>
      <td className="py-1 pr-3 text-right tabular-nums">
        {orDash(item.difference, formatSignedMoney)}
      </td>
      <td className="py-1 text-right tabular-nums">
        {orDash(item.difference_percent, formatSignedPercent)}
      </td>
    </tr>
  );
}

function Flagged({ year, names }: { year: BaselineYearResponse; names: Names }) {
  const flagged = year.symbols.filter((s) => s.missing_months.length > 0);
  if (flagged.length === 0) return null;
  return (
    <ul className="mt-2 text-sm text-status-warning-text">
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

function YearBlock({ year, names }: { year: BaselineYearResponse; names: Names }) {
  const t = year.totals;
  const partial = year.last_month < 12;
  return (
    <div className="mt-4">
      <h3 className="font-medium">
        {year.year}{" "}
        <span className="text-sm font-normal text-muted-foreground">
          {monthName(year.first_month)} to {monthName(year.last_month)} {year.year}
          {partial && " (so far)"}
        </span>
      </h3>
      <table className="mt-1 w-full text-sm">
        <caption className="pb-1 text-left text-sm text-muted-foreground">
          Baseline {year.year}
        </caption>
        <thead>
          <tr className="border-b text-left">
            <th className="py-1 pr-3">ETF</th>
            <th className="py-1 pr-3 text-right">Actual price</th>
            <th className="py-1 pr-3 text-right">Baseline price</th>
            <th className="py-1 pr-3 text-right">Actual proceeds</th>
            <th className="py-1 pr-3 text-right">Baseline proceeds</th>
            <th className="py-1 pr-3 text-right">Difference</th>
            <th className="py-1 text-right">Difference %</th>
          </tr>
        </thead>
        <tbody>
          {year.symbols.map((s) => (
            <SymbolRow key={s.symbol_id} item={s} names={names} />
          ))}
          <tr className="font-medium">
            <th scope="row" className="py-1 pr-3 text-left">
              Total
            </th>
            <td className="py-1 pr-3" />
            <td className="py-1 pr-3" />
            <td className="py-1 pr-3 text-right tabular-nums">
              {orDash(t.actual_proceeds, formatMoney)}
            </td>
            <td className="py-1 pr-3 text-right tabular-nums">
              {orDash(t.baseline_proceeds, formatMoney)}
            </td>
            <td className="py-1 pr-3 text-right tabular-nums">
              {orDash(t.difference, formatSignedMoney)}
            </td>
            <td className="py-1 text-right tabular-nums">
              {orDash(t.difference_percent, formatSignedPercent)}
            </td>
          </tr>
        </tbody>
      </table>
      {year.symbols.some((s) => !t.compared_symbol_ids.includes(s.symbol_id)) && (
        <p className="mt-1 text-sm text-muted-foreground">
          Totals cover compared ETFs only; an ETF without closes is left out.
        </p>
      )}
      <Flagged year={year} names={names} />
    </div>
  );
}

function YearsTable({ years }: { years: BaselineYearResponse[] }) {
  return (
    <table className="w-full text-sm">
      <caption className="sr-only">Baseline by year</caption>
      <thead>
        <tr className="border-b text-left">
          <th className="py-1 pr-3">Year</th>
          <th className="py-1 pr-3 text-right">Actual proceeds</th>
          <th className="py-1 text-right">Baseline proceeds</th>
        </tr>
      </thead>
      <tbody>
        {years.map((y) => (
          <tr key={y.year} className="border-b last:border-0">
            <th scope="row" className="py-1 pr-3 text-left">
              {y.year}
            </th>
            <td className="py-1 pr-3 text-right tabular-nums">
              {orDash(y.totals.actual_proceeds, formatMoney)}
            </td>
            <td className="py-1 text-right tabular-nums">
              {orDash(y.totals.baseline_proceeds, formatMoney)}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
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
  const [table, setTable] = useState(false);
  const years = query.data?.pages.flatMap((page) => page.items) ?? [];
  const currentYearEmpty = query.isSuccess && years.length > 0 && years[0].year !== year;
  return (
    <section aria-labelledby="baseline-heading" className="mt-6">
      <Card>
        <CardContent>
          <div className="flex items-center justify-between gap-3">
            <h2 id="baseline-heading" className="text-lg font-semibold">
              Baseline comparison
            </h2>
            {years.length > 0 && (
              <Button variant="secondary" onClick={() => setTable((v) => !v)}>
                {table ? "Show as chart" : "Show as table"}
              </Button>
            )}
          </div>
          <p className="text-sm text-muted-foreground">
            The same euros sold in equal monthly parts, each at the first trading-day close of the
            month, against what you did.
          </p>
          {query.isPending && <p className="mt-2 text-sm text-muted-foreground">Loading…</p>}
          {query.isError && (
            <p role="alert" className="mt-2 text-sm text-destructive">
              {problemDetailOr(query.error, "Could not load the baseline comparison.")}
            </p>
          )}
          {query.isSuccess && years.length === 0 && (
            <p className="mt-2 text-sm">No sales yet, so there is nothing to compare.</p>
          )}
          {currentYearEmpty && (
            <p className="mt-2 text-sm">{year}: no sales yet, so there is nothing to compare.</p>
          )}
          {years.length > 0 && (
            <div className="mt-3">
              {table ? (
                <YearsTable years={years} />
              ) : (
                <Suspense
                  fallback={<div className="h-64 w-full animate-pulse rounded-md bg-muted" />}
                >
                  <BaselineChart years={years} />
                </Suspense>
              )}
            </div>
          )}
          {years.map((y) => (
            <YearBlock key={y.year} year={y} names={names} />
          ))}
          {query.hasNextPage && (
            <Button
              variant="outline"
              className="mt-3"
              disabled={query.isFetchingNextPage}
              onClick={() => void query.fetchNextPage()}
            >
              Earlier years
            </Button>
          )}
          <AdviceNotice className="mt-4" />
        </CardContent>
      </Card>
    </section>
  );
}
