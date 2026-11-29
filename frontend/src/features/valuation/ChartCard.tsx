import { LineChart, Table2 } from "lucide-react";
import { lazy, Suspense, useMemo, useState, type ReactNode } from "react";
import type { ModelId, ProjectionResponse, TargetsResponse } from "@/api/generated";
import { LoadMoreButton } from "@/components/LoadMoreButton";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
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
import { formatDate, formatPrice } from "@/lib/format";
import { cn } from "@/lib/utils";
import { MODEL_TOKEN, periodText, sourceName, TARGET_TOKEN, windowPhrase } from "./labels";

const ProjectionChart = lazy(() => import("./ProjectionChart"));

type View = "chart" | "table";
const VIEWS: { value: View; label: ReactNode }[] = [
  {
    value: "chart",
    label: (
      <span className="inline-flex items-center gap-1.5">
        <LineChart aria-hidden="true" className="size-4" />
        Chart
      </span>
    ),
  },
  {
    value: "table",
    label: (
      <span className="inline-flex items-center gap-1.5">
        <Table2 aria-hidden="true" className="size-4" />
        Show as table
      </span>
    ),
  },
];
const HISTORY_PAGE = 8;

const swatch = (token: string, on: boolean) => ({
  color: `var(--${token})`,
  background: on ? `color-mix(in srgb, var(--${token}) 20%, transparent)` : "transparent",
});

/** The legend (Main l.150-156): Price, a toggle per model, and the target source chip. */
function Legend({
  projection: p,
  hidden,
  onToggle,
}: {
  projection: ProjectionResponse;
  hidden: ModelId[];
  onToggle: (model: ModelId) => void;
}) {
  return (
    <div
      role="group"
      aria-label="Models shown in the chart"
      className="flex flex-wrap items-center gap-2"
    >
      <span className="inline-flex h-7 items-center gap-1.5 px-2 text-small">
        <span aria-hidden="true" className="h-0.5 w-3.5 bg-chart-price" />
        Price
      </span>
      {p.models.map((m) => {
        const noTargets = m.targets === null;
        const on = !noTargets && !hidden.includes(m.model);
        return (
          <button
            key={m.model}
            type="button"
            aria-pressed={on}
            disabled={noTargets}
            onClick={() => onToggle(m.model)}
            className={cn(
              "inline-flex h-7 items-center gap-1.5 rounded-md border border-border px-2 text-small disabled:cursor-not-allowed",
              on ? "bg-card text-foreground" : "bg-muted text-muted-foreground",
            )}
          >
            <span
              aria-hidden="true"
              className={cn(
                "h-2.5 w-3.5 rounded-[2px] border-[1.5px] border-current",
                !on && "opacity-25",
              )}
              style={swatch(MODEL_TOKEN[m.model], on)}
            />
            {m.model_name}
            {noTargets && <span className="text-xs text-muted-foreground">· no targets</span>}
          </button>
        );
      })}
      <span className="inline-flex h-7 items-center gap-1.5 rounded-md border border-target-source px-2 text-small font-semibold">
        <span
          aria-hidden="true"
          className="h-2.5 w-3.5 rounded-[2px] border-2 border-current"
          style={swatch(TARGET_TOKEN, true)}
        />
        {sourceName(p)}
        <TargetTag />
      </span>
    </div>
  );
}

/** The dark "target" tag after the target source's name. */
export function TargetTag() {
  return (
    <span className="rounded-sm bg-foreground px-[5px] text-[11px] font-semibold text-background">
      target
    </span>
  );
}

function priceCells(t: TargetsResponse | null, currency: string) {
  const cell = (value: string | undefined) => (
    <TableCell align="right" className={cn("tnum", !value && "text-muted-foreground")}>
      {value ? formatPrice(value, currency) : "—"}
    </TableCell>
  );
  return (
    <>
      {cell(t?.low)}
      {cell(t?.fair)}
      {cell(t?.high)}
    </>
  );
}

/** "Show as table" (Main l.197-211): the targets per model and the closes of the period. */
function TablesView({ projection: p }: { projection: ProjectionResponse }) {
  const [rows, setRows] = useState(HISTORY_PAGE);
  const recent = p.history.slice(-rows).reverse();
  return (
    <div className="grid items-start gap-4 lg:grid-cols-12">
      <div className="lg:col-span-7">
        <p className="mb-1.5 text-caption text-muted-foreground">
          Targets on {formatDate(p.window_end)}
        </p>
        <Table aria-label={`Targets on ${formatDate(p.window_end)}`}>
          <TableHeader>
            <TableRow>
              <TableHead>Model</TableHead>
              <TableHead align="right">Low</TableHead>
              <TableHead align="right">Fair</TableHead>
              <TableHead align="right">High</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {p.models.map((m) => (
              <TableRow key={m.model}>
                <TableCell>{m.model_name}</TableCell>
                {priceCells(m.targets, p.currency)}
              </TableRow>
            ))}
            <TableRow emphasis="target">
              <TableCell>{sourceName(p)}</TableCell>
              {priceCells(p.target_source.targets, p.currency)}
            </TableRow>
          </TableBody>
        </Table>
      </div>
      <div className="lg:col-span-5">
        <p className="mb-1.5 text-caption text-muted-foreground">Price history ({periodText(p)})</p>
        <Table aria-label={`Price history (${periodText(p)})`}>
          <TableHeader>
            <TableRow>
              <TableHead>Date</TableHead>
              <TableHead align="right">Close</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {recent.map((c) => (
              <TableRow key={c.date}>
                <TableCell className="tnum">{formatDate(c.date)}</TableCell>
                <TableCell align="right" className="tnum">
                  {formatPrice(c.close, p.currency)}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
        {rows < p.history.length && (
          <LoadMoreButton
            className="mt-2"
            loading={false}
            onClick={() => setRows((n) => n + HISTORY_PAGE)}
          />
        )}
      </div>
    </div>
  );
}

const PLOT = "h-[504px] w-full";

function PlotSkeleton() {
  return (
    <div aria-busy="true" className="flex gap-4">
      <div className="flex flex-col justify-between py-1">
        {[0, 1, 2, 3, 4].map((n) => (
          <Skeleton key={n} className="h-3 w-10" />
        ))}
      </div>
      <div className="flex flex-1 flex-col gap-11">
        <Skeleton className="h-[372px] w-full rounded-md" />
        <Skeleton className="h-9 w-full rounded-md" />
      </div>
    </div>
  );
}

/** "Price and targets" (Main l.141-224): the one chart of the page, or its table alternative. */
export function ChartCard({
  projection: p,
  recalculating,
}: {
  projection: ProjectionResponse;
  recalculating: boolean;
}) {
  const [view, setView] = useState<View>("chart");
  const [hidden, setHidden] = useState<ModelId[]>([]);
  const toggle = (model: ModelId) =>
    setHidden((h) => (h.includes(model) ? h.filter((x) => x !== model) : [...h, model]));
  const end = formatDate(p.window_end);
  const period = periodText(p);
  const name = sourceName(p);
  const modelNames = useMemo(
    () => Object.fromEntries(p.models.map((m) => [m.model, m.model_name])),
    [p.models],
  );
  const high = p.target_source.targets?.high;
  const label =
    `Price over the ${period} analysis period, with low, fair and high bands per model from today to ${end}.` +
    (high ? ` Target source high ${formatPrice(high, p.currency)}.` : "") +
    " Use Show as table for exact values.";

  return (
    <Card aria-label="Price and targets">
      <CardHeader
        className="items-start"
        actions={
          <SegmentedControl
            aria-label="View"
            options={VIEWS}
            value={view}
            onValueChange={setView}
          />
        }
      >
        <CardTitle className="text-card-title">Price and targets</CardTitle>
        <CardDescription>
          Daily close over the {period} analysis period. Bands run from today to {end}, the end of
          the {windowPhrase(p.window)} sell window.
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-3.5">
        <Legend projection={p} hidden={hidden} onToggle={toggle} />
        {recalculating ? (
          <PlotSkeleton />
        ) : view === "table" ? (
          <TablesView projection={p} />
        ) : (
          <>
            <Suspense fallback={<Skeleton className={PLOT} />}>
              <ProjectionChart
                className={PLOT}
                label={label}
                history={p.history}
                bands={p.bands}
                hidden={hidden}
                windowEnd={p.window_end}
                periodStart={p.period.start}
                targetName={name}
                modelNames={modelNames}
                currency={p.currency}
              />
            </Suspense>
            <p className="text-xs text-muted-foreground">
              Shaded band: low to high. Dashed line: fair. Bands start at today's close and end on{" "}
              {end}. Drag the slider or scroll in the chart to zoom; the slider spans the {period}{" "}
              analysis period.
            </p>
          </>
        )}
      </CardContent>
    </Card>
  );
}
