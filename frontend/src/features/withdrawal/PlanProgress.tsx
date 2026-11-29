import type { PlanResponse, PlanSummary } from "@/api/generated";
import { Card } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { formatMoney, formatPercent, toPercent } from "@/lib/format";
import { toPlainNumber } from "@/lib/plainNumber";
import { isZero } from "@/lib/tone";
import { openMonthsText } from "./text";

const HATCH =
  "border border-input bg-[repeating-linear-gradient(135deg,var(--chart-zoom)_0_3px,transparent_3px_6px)]";

function Figure({
  caption,
  value,
  sub,
  swatch,
}: {
  caption: string;
  value: string;
  sub: string | null;
  swatch?: string;
}) {
  return (
    <div>
      <div className="flex items-center gap-1.5 text-caption text-muted-foreground">
        {swatch && <span aria-hidden="true" className={`size-2.5 rounded-[2px] ${swatch}`} />}
        {caption}
      </div>
      <div className="tnum font-semibold">{value}</div>
      {sub && <div className="text-small text-muted-foreground">{sub}</div>}
    </div>
  );
}

/** "92% of target": the API's fraction as a whole percentage. */
const ofTarget = (fraction: string | null | undefined) =>
  fraction === null || fraction === undefined
    ? null
    : `${formatPercent(toPercent(fraction), 0)} of target`;

function stillPlannedSub(summary: PlanSummary, openMonths: number[]) {
  return isZero(summary.still_planned ?? "0") ? "at today's labels" : openMonthsText(openMonths);
}

/**
 * D09 Yearly progress (WP-06 to WP-10): withdrawn of the target, the navy bar with the hatched
 * still-planned segment and the four figures. Every figure is the API's.
 */
export function PlanProgress({
  plan,
  dividendsCount,
}: {
  plan: PlanResponse;
  /** The year's dividends setting; undefined while it loads. */
  dividendsCount: boolean | undefined;
}) {
  const s = plan.summary;
  if (!s) return null;
  const openMonths = (plan.months ?? []).filter((m) => m.kind !== "past").map((m) => m.month);
  const dividends =
    dividendsCount && s.dividends_included != null
      ? `incl. dividends ${formatMoney(s.dividends_included)}`
      : null;
  return (
    <Card aria-labelledby="progress-heading" className="col-span-12 gap-3 p-5 lg:col-span-8">
      <div className="flex items-baseline justify-between text-body-strong text-muted-foreground">
        <h2 id="progress-heading">Yearly progress</h2>
        <span className="text-small">{plan.year}</span>
      </div>
      <p className="tnum text-kpi">
        Withdrawn {formatMoney(s.withdrawn_so_far)}{" "}
        <span className="text-base font-normal text-muted-foreground">
          of {formatMoney(s.target)} ({plan.year})
        </span>
      </p>
      {s.progress != null && (
        <Progress
          aria-label="Withdrawn this year"
          className="h-3"
          max={100}
          value={toPlainNumber(toPercent(s.progress))}
          projected={
            s.projected_progress == null
              ? undefined
              : toPlainNumber(toPercent(s.projected_progress))
          }
        />
      )}
      <div className="grid grid-cols-4 gap-4">
        <Figure
          caption="Withdrawn"
          swatch="bg-primary"
          value={formatMoney(s.withdrawn_so_far)}
          sub={dividends}
        />
        <Figure
          caption="Still planned"
          swatch={HATCH}
          value={formatMoney(s.still_planned ?? "0")}
          sub={stillPlannedSub(s, openMonths)}
        />
        <Figure
          caption="Projected year-end"
          value={formatMoney(s.projected_year_end)}
          sub={ofTarget(s.projected_progress)}
        />
        <Figure
          caption="Short of target"
          value={formatMoney(s.shortfall)}
          sub={`not carried into ${plan.year + 1}`}
        />
      </div>
      <p className="border-t border-border pt-3 text-small text-muted-foreground">
        Soft target — a shortfall is spread over the remaining months, never forced.
        {dividendsCount && " Dividends count toward the target (setting)."}
      </p>
    </Card>
  );
}
