import { AlertTriangle } from "lucide-react";
import type {
  AccuracyResponse,
  ModelProjectionResponse,
  ProjectionResponse,
  TargetsResponse,
  ValuationLabel,
} from "@/api/generated";
import { ValuationLabelBadge } from "@/components/ValuationLabelBadge";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { InfoTooltip } from "@/components/ui/tooltip";
import {
  formatDate,
  formatInteger,
  formatPrice,
  formatRatio,
  formatSignedRatio,
} from "@/lib/format";
import { toPlainNumber } from "@/lib/plainNumber";
import { cn } from "@/lib/utils";
import { TargetTag } from "./ChartCard";
import {
  MODEL_TOKEN,
  periodText,
  sourceName,
  summarySentence,
  TARGET_TOKEN,
  windowPhrase,
  windowText,
} from "./labels";

const GROUP = "border-l border-border";
const MUTED = "text-muted-foreground";

/** The three accuracy cells, each under its own header; every figure and state comes from the API. */
function AccuracyCells({ accuracy: a }: { accuracy: AccuracyResponse }) {
  const cell = (value: string, muted: boolean, className = "") => (
    <TableCell align="right" className={cn("tnum align-top", muted && MUTED, className)}>
      {value}
    </TableCell>
  );
  if (a.status === "not_enough_history") {
    return (
      <>
        {/* Wraps onto two lines, as in the design, so the Samples column stays in the card. */}
        {cell("Not enough history", true, cn(GROUP, "whitespace-normal"))}
        {cell("—", true)}
        {cell(`${formatInteger(a.samples ?? 0)} of ${formatInteger(a.min_samples)}`, true)}
      </>
    );
  }
  if (a.status === "not_applicable" || a.hit_rate === null || a.median_error === null) {
    return (
      <>
        {cell("n/a", true, GROUP)}
        {cell("n/a", true)}
        {cell("—", true)}
      </>
    );
  }
  return (
    <>
      {cell(formatRatio(a.hit_rate, 0), false, GROUP)}
      {cell(formatSignedRatio(a.median_error), false)}
      {cell(a.samples === null ? "—" : formatInteger(a.samples), false)}
    </>
  );
}

function PriceCells({
  targets: t,
  currency,
}: {
  targets: TargetsResponse | null;
  currency: string;
}) {
  return (
    <>
      {[t?.low, t?.fair, t?.high].map((value, i) => (
        <TableCell key={i} align="right" className={cn("tnum align-top", !value && MUTED)}>
          {value ? formatPrice(value, currency) : "—"}
        </TableCell>
      ))}
    </>
  );
}

/** Place of a price on the shared range scale, in percent (presentation only). */
type Scale = (price: string) => number;

/** One scale for every row's range and the last close, with a 4% margin (Main script l.372-375). */
function rangeScale(p: ProjectionResponse, lastClose: string): Scale {
  const prices = [lastClose];
  for (const t of [...p.models.map((m) => m.targets), p.target_source.targets]) {
    if (t) prices.push(t.low, t.high);
  }
  const values = prices.map(toPlainNumber);
  let min = Math.min(...values);
  let max = Math.max(...values);
  const pad = (max - min) * 0.04 || 1;
  min -= pad;
  max += pad;
  return (price) => ((toPlainNumber(price) - min) / (max - min)) * 100;
}

/** The "Range vs last close" mini bar: low to high, fair as a tick, the last close dashed. */
function RangeBar({
  targets: t,
  token,
  emphasised,
  scale,
  lastClose,
}: {
  targets: TargetsResponse | null;
  token: string;
  emphasised: boolean;
  scale: Scale;
  lastClose: string | null;
}) {
  return (
    <div aria-hidden="true" data-range className="relative h-5 w-[150px]">
      <div className="absolute inset-x-0 top-[9px] h-0.5 bg-chart-grid" />
      {t && (
        <>
          <div
            className={cn(
              "absolute top-1 h-3 rounded-[2px]",
              emphasised ? "opacity-45" : "opacity-30",
            )}
            style={{
              left: `${scale(t.low)}%`,
              width: `${scale(t.high) - scale(t.low)}%`,
              background: `var(--${token})`,
            }}
          />
          <div
            className="absolute top-px -ml-px h-[18px] w-0.5"
            style={{ left: `${scale(t.fair)}%`, background: `var(--${token})` }}
          />
        </>
      )}
      {lastClose && (
        <div
          className="absolute -top-0.5 h-6 border-l border-dashed border-foreground"
          style={{ left: `${scale(lastClose)}%` }}
        />
      )}
    </div>
  );
}

function ScoreCell({
  label,
  score,
  targetsOnly,
}: {
  label: ValuationLabel | null;
  score: number | null;
  targetsOnly: boolean;
}) {
  return (
    <TableCell className="align-top">
      {label && score !== null ? (
        <ValuationLabelBadge label={label} score={score} />
      ) : (
        <span className="flex flex-col gap-0.5">
          <span className={MUTED} aria-label="No score">
            —
          </span>
          {targetsOnly && (
            <span className={cn("text-small font-normal", MUTED)}>adds targets only</span>
          )}
        </span>
      )}
    </TableCell>
  );
}

/** The model cell: colour swatch, name, an optional note and an optional too-few-data badge. */
function ModelCell({
  name,
  token,
  note,
  target = false,
  warnings = [],
}: {
  name: string;
  token: string;
  note: string | null;
  target?: boolean;
  warnings?: ModelProjectionResponse["warnings"];
}) {
  return (
    // Narrower than the design's 250px: the 4-decimal prices (Grill Decision 9) take the room.
    <TableCell className="min-w-[200px] align-top whitespace-normal">
      <div className="flex items-start gap-2">
        <span
          aria-hidden="true"
          className="mt-1 size-2.5 flex-none rounded-[2px]"
          style={{ background: `var(--${token})` }}
        />
        <div className="flex flex-col items-start gap-[3px]">
          <span className="inline-flex items-center gap-1.5">
            {name}
            {target && <TargetTag />}
          </span>
          {note && <span className={cn("text-small font-normal", MUTED)}>{note}</span>}
          {warnings.map((w) => (
            <Badge
              key={w.kind}
              variant="warning"
              className="h-auto min-h-[22px] items-start py-0.5 whitespace-normal [&_svg]:mt-0.5"
            >
              <AlertTriangle aria-hidden="true" />
              Too few data: {formatInteger(w.have)} of {formatInteger(w.need)} closes needed
            </Badge>
          ))}
        </div>
      </div>
    </TableCell>
  );
}

/** The note under a model's name: its touch chance, or why it gives no targets. */
function modelNote(p: ProjectionResponse, m: ModelProjectionResponse): string | null {
  if (m.targets === null && m.no_value_reason) {
    const isDefault = m.model === p.target_source.default_model;
    return `${m.no_value_reason}${isDefault ? " · your default model" : ""}`;
  }
  if (m.touch_probability !== null) {
    return `Chance to touch the high within ${windowText(p.window)}: ${formatRatio(m.touch_probability, 0)}`;
  }
  return null;
}

const HEADERS = (
  <TableRow>
    <TableHead>Model</TableHead>
    <TableHead align="right">Low</TableHead>
    <TableHead align="right">Fair</TableHead>
    <TableHead align="right">High</TableHead>
    <TableHead className="w-[168px]">Range vs last close</TableHead>
    <TableHead>Score</TableHead>
    <TableHead align="right" className={GROUP}>
      <span className="inline-flex items-center gap-0.5">
        Hit rate
        <InfoTooltip label="What are hit rate and median error?">
          <b>Hit rate:</b> share of past dates where the high was reached within the same window
          length.
          <br />
          <b>Median error:</b> typical distance between the fair target and the actual price at
          window end.
        </InfoTooltip>
      </span>
    </TableHead>
    <TableHead align="right">Median error</TableHead>
    <TableHead align="right">Samples</TableHead>
  </TableRow>
);

function ComparisonHeader({ projection: p }: { projection: ProjectionResponse }) {
  const phrase = windowPhrase(p.window);
  return (
    <CardHeader>
      <CardTitle id="model-comparison" className="text-card-title">
        Model comparison
      </CardTitle>
      <CardDescription>
        Targets on {formatDate(p.window_end)} for a {phrase} sell window, learned from the{" "}
        {periodText(p)} analysis period. Accuracy tests the same models on past {phrase} windows in
        that period.
      </CardDescription>
    </CardHeader>
  );
}

/** D08 comparison card: one row per model and a final emphasised row for the target source. */
export function ComparisonTable({ projection: p }: { projection: ProjectionResponse }) {
  const source = p.target_source;
  const lastClose = p.history.at(-1)?.close ?? null;
  const scale = rangeScale(p, lastClose ?? source.targets?.fair ?? "0");
  return (
    <Card aria-labelledby="model-comparison">
      <ComparisonHeader projection={p} />
      <CardContent className="flex flex-col gap-3.5">
        <Table>
          <caption className="sr-only">
            Target prices, score and accuracy per model, with the target source in the last row
          </caption>
          <TableHeader>{HEADERS}</TableHeader>
          <TableBody>
            {p.models.map((m) => (
              <TableRow key={m.model}>
                <ModelCell
                  name={m.model_name}
                  token={MODEL_TOKEN[m.model]}
                  note={modelNote(p, m)}
                  warnings={m.warnings.filter((w) => w.kind === "too_few_data")}
                />
                <PriceCells targets={m.targets} currency={p.currency} />
                <TableCell className="align-top">
                  <RangeBar
                    targets={m.targets}
                    token={MODEL_TOKEN[m.model]}
                    emphasised={false}
                    scale={scale}
                    lastClose={lastClose}
                  />
                </TableCell>
                <ScoreCell
                  label={m.label}
                  score={m.score}
                  // Monte Carlo never gives a score by design (spec 08, design VA-50); the API has
                  // no flag for it, and a model with too few data to score is not "targets only".
                  targetsOnly={m.model === "monte_carlo" && m.score === null}
                />
                <AccuracyCells accuracy={m.accuracy} />
              </TableRow>
            ))}
            <TableRow emphasis="target">
              <ModelCell
                name={sourceName(p)}
                token={TARGET_TOKEN}
                note={source.summary ? summarySentence(source.summary) : null}
                target
              />
              <PriceCells targets={source.targets} currency={p.currency} />
              <TableCell className="align-top">
                <RangeBar
                  targets={source.targets}
                  token={TARGET_TOKEN}
                  emphasised
                  scale={scale}
                  lastClose={lastClose}
                />
              </TableCell>
              <ScoreCell label={source.label} score={source.score} targetsOnly={false} />
              <AccuracyCells accuracy={source.accuracy} />
            </TableRow>
          </TableBody>
        </Table>
        <div className="grid gap-4 text-xs text-muted-foreground md:grid-cols-3">
          <p>
            <b className="font-semibold text-foreground">Hit rate</b>: how often, on past dates in
            the {periodText(p)} period, the price reached the model's high within{" "}
            {windowText(p.window)}. Higher means a limit order at the high would have filled more
            often.
          </p>
          <p>
            <b className="font-semibold text-foreground">Median error</b>: typical gap between the
            fair target and the actual close at window end. Negative means the price usually ended
            below the fair target, so the model was too high.
          </p>
          <p>
            <b className="font-semibold text-foreground">Samples</b>: past dates tested, each using
            only prices known on that date. Range: low to high band, fair as a tick, last close as a
            dashed line.
          </p>
        </div>
      </CardContent>
    </Card>
  );
}

/** The recalculating comparison card: the real headers over skeleton cells (Main l.291-297). */
export function ComparisonSkeleton({ projection: p }: { projection: ProjectionResponse }) {
  const widths = ["w-[190px]", "ml-auto w-16", "ml-auto w-16", "ml-auto w-16", "h-3 w-[150px]"];
  return (
    <Card aria-labelledby="model-comparison" aria-busy="true">
      <ComparisonHeader projection={p} />
      <CardContent>
        <Table>
          <TableHeader>{HEADERS}</TableHeader>
          <TableBody>
            {[1, 2, 3, 4, 5].map((row) => (
              <TableRow key={row}>
                {widths.map((w, i) => (
                  <TableCell key={i}>
                    <Skeleton className={cn("h-3.5", w)} />
                  </TableCell>
                ))}
                <TableCell>
                  <Skeleton className="h-[22px] w-[110px]" />
                </TableCell>
                {["w-10", "w-[50px]", "w-10"].map((w, i) => (
                  <TableCell key={i} className={i === 0 ? GROUP : undefined}>
                    <Skeleton className={cn("ml-auto h-3.5", w)} />
                  </TableCell>
                ))}
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </CardContent>
    </Card>
  );
}
