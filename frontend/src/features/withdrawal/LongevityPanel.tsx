import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { lazy, Suspense, useState, type FormEvent } from "react";
import type { LongevityResponse } from "@/api/generated";
import { getWithdrawalLongevityOptions } from "@/api/generated/@tanstack/react-query.gen";
import { AdviceNotice } from "@/components/AdviceNotice";
import { Field } from "@/components/FormField";
import { KpiTile } from "@/components/KpiTile";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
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
import { parseDecimalInput } from "@/lib/decimal";
import { formatAmount, formatInteger, formatMoney, formatYearOf } from "@/lib/format";
import { problemDetailOr } from "@/lib/problem";
import { cn } from "@/lib/utils";
import type { ChartSeries } from "./LongevityChart";
import { SETTINGS_LINK } from "./PlanBits";
import { horizonYears, wholeLifetimeText } from "./text";

const LongevityChart = lazy(() => import("./LongevityChart"));

type View = "chart" | "table";

const VIEWS = [
  { value: "chart", label: "Chart" },
  { value: "table", label: "Show as table" },
] as const;

/** A what-if amount typed the Dutch way, as the plain decimal string the API takes (at most 2 decimals). */
function parseTarget(text: string): string | null {
  const plain = parseDecimalInput(text);
  return plain !== null && /^\d+(\.\d{1,2})?$/.test(plain) ? plain : null;
}

/** The Assumptions line (WP-55): only what the API gives, years only. */
function assumptionsText(data: LongevityResponse): string | null {
  if (data.history_start === null || data.last_price_date === null) return null;
  const paths =
    `${formatInteger(data.paths)} simulated paths over the Max period (combined portfolio value, ` +
    `${formatYearOf(data.history_start)}–${formatYearOf(data.last_price_date)})` +
    (data.seeded === false ? "" : ", seeded");
  const parts = [paths];
  if (data.monthly_withdrawal != null) {
    parts.push(`${formatMoney(data.monthly_withdrawal)} withdrawn monthly`);
  }
  if (data.holdings_value != null) {
    parts.push(`current holdings ${formatMoney(data.holdings_value)}`);
  }
  parts.push(`${horizonYears(data.horizon_months)}-year horizon`);
  parts.push(data.inflation_adjusted ? "adjusted for inflation" : "no inflation adjustment");
  return `${parts.join(" · ")}.`;
}

function Figure({
  label,
  lifetime,
  horizon,
}: {
  label: string;
  lifetime: NonNullable<LongevityResponse["median"]>;
  horizon: number;
}) {
  const until = !lifetime.beyond_horizon && lifetime.until_year != null;
  return (
    <div className="flex-1 rounded-md border border-border p-3">
      <KpiTile
        variant="figure"
        headingLevel={3}
        label={label}
        value={wholeLifetimeText(lifetime, horizon)}
        sub={until ? <span>until about {lifetime.until_year}</span> : undefined}
      />
    </div>
  );
}

/** A series toggle (.ep-chart-legend): a swatch and a name, pressed while the series shows. */
function LegendChip({
  label,
  pressed,
  swatch,
  onToggle,
}: {
  label: string;
  pressed: boolean;
  swatch: string;
  onToggle: () => void;
}) {
  return (
    <button
      type="button"
      aria-pressed={pressed}
      onClick={onToggle}
      className={cn(
        "flex h-7 items-center gap-2 rounded-md border border-border bg-card px-2.5 text-small text-foreground",
        !pressed && "text-muted-foreground opacity-60",
      )}
    >
      <span aria-hidden="true" className={cn("w-3.5 rounded-sm", swatch)} />
      {label}
    </button>
  );
}

/** The table stops at the year the median runs out (the API names it), that row marked. */
function PercentilesTable({ data }: { data: LongevityResponse }) {
  const end = data.median_zero_year ?? null;
  const rows = (data.percentiles ?? []).filter((p) => end === null || p.year <= end);
  return (
    <Table aria-label="Projected portfolio value">
      <TableHeader>
        <TableRow>
          <TableHead>Year</TableHead>
          <TableHead align="right">10th percentile</TableHead>
          <TableHead align="right">Median</TableHead>
          <TableHead align="right">90th percentile</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {rows.map((p) => (
          <TableRow key={p.year}>
            <TableCell>
              {p.year}
              {p.year === end && <span className="ml-2 text-muted-foreground">runs out</span>}
            </TableCell>
            <TableCell align="right">{formatMoney(p.p10)}</TableCell>
            <TableCell align="right">{formatMoney(p.p50)}</TableCell>
            <TableCell align="right">{formatMoney(p.p90)}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}

/** WP-54: try another yearly target; it changes nothing that is saved. */
function WhatIf({
  saved,
  active,
  onTry,
  onClear,
}: {
  saved: string | null;
  active: boolean;
  onTry: (target: string) => void;
  onClear: () => void;
}) {
  // Until something is typed, the field shows the target the projection is for.
  const [typed, setTyped] = useState<string | null>(null);
  const [invalid, setInvalid] = useState(false);
  const text = typed ?? (saved === null ? "" : formatAmount(saved));
  function submit(event: FormEvent) {
    event.preventDefault();
    const target = parseTarget(text);
    setInvalid(target === null);
    if (target !== null) onTry(target);
  }
  return (
    <form onSubmit={submit}>
      <Field
        label="Try another yearly target"
        hint="Doesn't change your plan or settings."
        error={invalid ? "Enter a valid amount, for example 30000 or 30000,50." : undefined}
      >
        {(control) => (
          <div className="flex gap-2">
            <Input
              {...control}
              prefix="€"
              numeric
              inputMode="decimal"
              value={text}
              onChange={(e) => {
                setTyped(e.target.value);
                setInvalid(false);
              }}
            />
            <Button type="submit" variant="outline">
              Project
            </Button>
            {active && (
              <Button
                type="button"
                variant="ghost"
                onClick={() => {
                  setTyped(null);
                  setInvalid(false);
                  onClear();
                }}
              >
                Use saved target
              </Button>
            )}
          </div>
        )}
      </Field>
    </form>
  );
}

function Result({ data, view }: { data: LongevityResponse; view: View }) {
  const [shown, setShown] = useState<ChartSeries>({ median: true, band: true });
  if (data.status === "no-target" || data.median === null || data.pessimistic === null) {
    return data.status === "no-history" ? (
      <p>There is not enough price history to project how long the portfolio lasts.</p>
    ) : (
      <p>
        <Link {...SETTINGS_LINK} className="text-primary underline">
          Set a yearly target
        </Link>{" "}
        to see how long the portfolio lasts.
      </p>
    );
  }
  const horizon = data.horizon_months;
  const hasPercentiles = (data.percentiles ?? []).length > 0;
  return (
    <>
      <p data-testid="longevity-result" className="text-body">
        At {formatMoney(data.target ?? "0")} a year, the portfolio is projected to last about{" "}
        <b>{wholeLifetimeText(data.median, horizon)}</b> (median),{" "}
        <b>{wholeLifetimeText(data.pessimistic, horizon)}</b> (pessimistic,{" "}
        {data.pessimistic_percentile}th percentile).
      </p>
      {data.what_if && (
        <p className="text-small font-medium text-status-warning-text">What-if, not saved.</p>
      )}
      <div className="flex gap-3">
        <Figure label="Median" lifetime={data.median} horizon={horizon} />
        <Figure
          label={`Pessimistic (${data.pessimistic_percentile}th percentile)`}
          lifetime={data.pessimistic}
          horizon={horizon}
        />
      </div>
      {hasPercentiles && view === "chart" && (
        <>
          <div className="flex flex-wrap gap-2">
            <LegendChip
              label="Median"
              pressed={shown.median}
              swatch="h-0.5 bg-foreground"
              onToggle={() => setShown((s) => ({ ...s, median: !s.median }))}
            />
            <LegendChip
              label="10th–90th percentile"
              pressed={shown.band}
              swatch="h-3 border border-model-monte-carlo bg-model-monte-carlo/20"
              onToggle={() => setShown((s) => ({ ...s, band: !s.band }))}
            />
          </div>
          <Suspense fallback={<Skeleton className="h-64 w-full" />}>
            <LongevityChart data={data} shown={shown} />
          </Suspense>
        </>
      )}
      {hasPercentiles && view === "table" && <PercentilesTable data={data} />}
    </>
  );
}

/** D09: how long the portfolio lasts at the yearly target. API figures only; a what-if is never saved. */
export function LongevityPanel() {
  const [whatIf, setWhatIf] = useState<string | null>(null);
  const [view, setView] = useState<View>("chart");
  const longevity = useQuery(
    getWithdrawalLongevityOptions(whatIf === null ? undefined : { query: { target: whatIf } }),
  );
  const data = longevity.data;
  const assumptions = data && data.median !== null ? assumptionsText(data) : null;
  return (
    <Card aria-labelledby="longevity-heading" className="col-span-12 gap-4 p-5 lg:col-span-5">
      <div className="flex items-center justify-between gap-3">
        <h3 id="longevity-heading" className="text-card-title">
          Longevity
        </h3>
        <SegmentedControl
          aria-label="Longevity view"
          options={VIEWS}
          value={view}
          onValueChange={setView}
          disabled={!data || data.median === null}
        />
      </div>
      {longevity.isPending && (
        <div role="status" aria-label="Loading longevity" className="flex flex-col gap-3">
          <Skeleton className="h-10 w-full" />
          <Skeleton className="h-56 w-full" />
        </div>
      )}
      {longevity.isError && (
        <Alert tone="error">
          {problemDetailOr(longevity.error, "Could not load the longevity projection.")}
        </Alert>
      )}
      {data && <Result data={data} view={view} />}
      {data && (
        <WhatIf
          saved={data.target}
          active={whatIf !== null}
          onTry={setWhatIf}
          onClear={() => setWhatIf(null)}
        />
      )}
      {assumptions && (
        <p
          data-testid="longevity-assumptions"
          className="border-t border-border pt-2.5 text-small text-muted-foreground"
        >
          <b>Assumptions:</b> {assumptions}
        </p>
      )}
      <AdviceNotice className="mt-auto" />
    </Card>
  );
}
