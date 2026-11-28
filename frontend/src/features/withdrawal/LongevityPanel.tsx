import { AdviceNotice } from "@/components/AdviceNotice";
import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { lazy, Suspense, useState } from "react";
import type { LifetimeSnapshotItem, LongevityResponse } from "@/api/generated";
import {
  getWithdrawalLongevityOptions,
  listWithdrawalLifetimeSnapshotsInfiniteOptions,
} from "@/api/generated/@tanstack/react-query.gen";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { parseDecimalInput } from "@/lib/decimal";
import { formatDate, formatFraction, formatInteger, formatMoney } from "@/lib/format";
import { SETTINGS_LINK } from "./PlanBits";
import { horizonYears, lifetimeText } from "./text";

const LongevityChart = lazy(() => import("./LongevityChart"));

/** A what-if amount typed the Dutch way, as the plain decimal string the API takes (at most 2 decimals). */
function parseTarget(text: string): string | null {
  const plain = parseDecimalInput(text);
  return plain !== null && /^\d+(\.\d{1,2})?$/.test(plain) ? plain : null;
}

function Result({ data }: { data: LongevityResponse }) {
  if (data.status === "no-target" || data.median === null || data.pessimistic === null) {
    return data.status === "no-history" ? (
      <p className="mt-2 text-sm">
        There is not enough price history to project how long the portfolio lasts.
      </p>
    ) : (
      <p className="mt-2 text-sm">
        <Link {...SETTINGS_LINK} className="text-primary underline">
          Set a yearly target
        </Link>{" "}
        to see how long the portfolio lasts.
      </p>
    );
  }
  const horizon = data.horizon_months;
  return (
    <>
      <p className="mt-2" data-testid="longevity-result">
        At {formatMoney(data.target ?? "0")} a year, the portfolio is projected to last about{" "}
        {lifetimeText(data.median, horizon)} (median), {lifetimeText(data.pessimistic, horizon)}{" "}
        (pessimistic, {data.pessimistic_percentile}th percentile).
      </p>
      {data.what_if && (
        <p className="text-sm font-medium text-status-warning-text">What-if, not saved.</p>
      )}
      {data.history_start !== null && data.last_price_date !== null && (
        <p className="mt-1 text-sm text-muted-foreground" data-testid="longevity-assumptions">
          {formatInteger(data.paths)} simulated paths over the Max period of price history, from{" "}
          {formatDate(data.history_start)} to {formatDate(data.last_price_date)}, with a{" "}
          {horizonYears(horizon)}-year horizon.
          {data.drift_annual !== null && data.volatility_annual !== null && (
            <>
              {" "}
              Annual drift {formatFraction(data.drift_annual)}, volatility{" "}
              {formatFraction(data.volatility_annual)}.
            </>
          )}
        </p>
      )}
    </>
  );
}

function WhatIf({
  active,
  onTry,
  onClear,
}: {
  active: boolean;
  onTry: (t: string) => void;
  onClear: () => void;
}) {
  const [text, setText] = useState("");
  const [invalid, setInvalid] = useState(false);
  return (
    <form
      className="mt-3 flex flex-wrap items-end gap-2"
      onSubmit={(e) => {
        e.preventDefault();
        const target = parseTarget(text);
        setInvalid(target === null);
        if (target !== null) onTry(target);
      }}
    >
      <label className="text-sm">
        What-if yearly target (€)
        <Input
          className="mt-1 w-40"
          inputMode="decimal"
          value={text}
          onChange={(e) => setText(e.target.value)}
          aria-invalid={invalid}
          aria-describedby={invalid ? "longevity-target-error" : undefined}
        />
      </label>
      <Button type="submit" variant="secondary">
        Try target
      </Button>
      {active && (
        <Button
          type="button"
          variant="outline"
          onClick={() => {
            setText("");
            setInvalid(false);
            onClear();
          }}
        >
          Use saved target
        </Button>
      )}
      {invalid && (
        <p id="longevity-target-error" role="alert" className="w-full text-sm text-destructive">
          Enter a valid amount, for example 30000 or 30000,50.
        </p>
      )}
    </form>
  );
}

function SnapshotsTable({ snapshots }: { snapshots: LifetimeSnapshotItem[] }) {
  return (
    <table className="w-full text-sm" aria-label="Lifetime by year">
      <thead>
        <tr className="border-b text-left">
          <th className="py-1 pr-3">Year</th>
          <th className="py-1 pr-3 text-right">Target</th>
          <th className="py-1 pr-3 text-right">Median</th>
          <th className="py-1 text-right">Pessimistic</th>
        </tr>
      </thead>
      <tbody>
        {snapshots.map((s) => (
          <tr key={s.year} className="border-b last:border-0">
            <th scope="row" className="py-1 pr-3 text-left">
              {s.year}
            </th>
            <td className="py-1 pr-3 text-right tabular-nums">{formatMoney(s.target)}</td>
            <td className="py-1 pr-3 text-right tabular-nums">
              {lifetimeText(s.median, s.horizon_months)}
            </td>
            <td className="py-1 text-right tabular-nums">
              {lifetimeText(s.pessimistic, s.horizon_months)}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/** D09: how long the portfolio lasts at the yearly target. API figures only; a what-if is never saved. */
export function LongevityPanel() {
  const [whatIf, setWhatIf] = useState<string | null>(null);
  const longevity = useQuery(
    getWithdrawalLongevityOptions(whatIf === null ? undefined : { query: { target: whatIf } }),
  );
  const snapshotsQuery = useInfiniteQuery({
    ...listWithdrawalLifetimeSnapshotsInfiniteOptions(),
    // An empty page param (not null): the generated client treats null as an object.
    initialPageParam: {} as { query?: { cursor?: string } } | string | null,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
  });
  const [table, setTable] = useState(false);
  const snapshots = snapshotsQuery.data?.pages.flatMap((page) => page.items) ?? [];
  return (
    <section aria-labelledby="longevity-heading" className="mt-6">
      <Card>
        <CardContent>
          <h2 id="longevity-heading" className="text-lg font-semibold">
            Portfolio longevity
          </h2>
          {longevity.isPending && <p className="mt-2 text-sm text-muted-foreground">Loading…</p>}
          {longevity.isError && (
            <p role="alert" className="mt-2 text-sm text-destructive">
              Could not load the longevity projection.
            </p>
          )}
          {longevity.data && <Result data={longevity.data} />}
          <WhatIf active={whatIf !== null} onTry={setWhatIf} onClear={() => setWhatIf(null)} />

          <div className="mt-6 flex items-center justify-between gap-3">
            <h3 className="font-medium">Lifetime at each year&apos;s saved target</h3>
            {snapshots.length > 0 && (
              <Button variant="secondary" onClick={() => setTable((v) => !v)}>
                {table ? "Show as chart" : "Show as table"}
              </Button>
            )}
          </div>
          {snapshotsQuery.isError && (
            <p role="alert" className="mt-2 text-sm text-destructive">
              Could not load the yearly snapshots.
            </p>
          )}
          {snapshotsQuery.isSuccess && snapshots.length === 0 && (
            <p className="mt-2 text-sm">No yearly snapshots yet.</p>
          )}
          {snapshots.length > 0 && (
            <div className="mt-3">
              {table ? (
                <SnapshotsTable snapshots={snapshots} />
              ) : (
                <Suspense
                  fallback={<div className="h-64 w-full animate-pulse rounded-md bg-muted" />}
                >
                  <LongevityChart snapshots={snapshots} />
                </Suspense>
              )}
            </div>
          )}
          {snapshotsQuery.hasNextPage && (
            <Button
              variant="outline"
              className="mt-3"
              disabled={snapshotsQuery.isFetchingNextPage}
              onClick={() => void snapshotsQuery.fetchNextPage()}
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
