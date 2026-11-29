import type { ValuationLabel } from "@/api/generated";
import { formatScore } from "@/lib/format";
import { cn } from "@/lib/utils";
import { LABEL_TEXT, ValuationLabelBadge } from "./ValuationLabelBadge";

const MIN = -100;
const MAX = 100;
const SPAN = MAX - MIN;

/** Place of a score on the scale, in percent of the track. */
const place = (score: number) => ((score - MIN) / SPAN) * 100;

/** Zone fills (bundle.css .ep-gauge-track): the subtle fill with a solid edge, solid when active. */
const ZONES: { label: ValuationLabel; idle: string; active: string }[] = [
  {
    label: "underpriced",
    idle: "border-valuation-underpriced bg-valuation-underpriced-subtle",
    active: "border-valuation-underpriced bg-valuation-underpriced",
  },
  {
    label: "on_price",
    idle: "border-valuation-on-price bg-valuation-on-price-subtle",
    active: "border-valuation-on-price bg-valuation-on-price",
  },
  {
    label: "overpriced",
    idle: "border-valuation-overpriced bg-valuation-overpriced-subtle",
    active: "border-valuation-overpriced bg-valuation-overpriced",
  },
];

type ValuationGaugeProps = {
  /** The target source's score (−100..+100) from the API; null when there is none. */
  score: number | null;
  /** The label the API gave that score; its zone is filled solid. */
  label: ValuationLabel | null;
  /** The configured label thresholds from the API (default ±33). */
  thresholds: { lower: number; upper: number };
  /** The analysis period of the score ("3Y"), shown in the title "Valuation score · 3Y". */
  period: string;
  className?: string;
};

/**
 * D00 ValuationGauge (bundle.css .ep-gauge*): plain HTML, no chart library and no gradient. The
 * title "Valuation score · {period}" with the badge (solid only for Overpriced, the one call-out;
 * bundle.css has no solid style for the others), the score as a kpi, a three-zone track sized by the thresholds, a dark marker at
 * the score and a scale with −100, the thresholds, 0, +100 and the end words.
 */
export function ValuationGauge({
  score,
  label,
  thresholds,
  period,
  className,
}: ValuationGaugeProps) {
  const { lower, upper } = thresholds;
  const widths = [lower - MIN, upper - lower, MAX - upper];
  const ticks = [MIN, lower, 0, upper, MAX].filter((t, i, all) => all.indexOf(t) === i);
  const valueText =
    score === null
      ? "No score"
      : `${formatScore(score)}, ${label ? LABEL_TEXT[label].toLowerCase() : "no label"}`;
  return (
    <div data-slot="valuation-gauge" className={cn("flex flex-col gap-2", className)}>
      <div className="flex items-center justify-between gap-3">
        <span className="text-caption text-muted-foreground">Valuation score · {period}</span>
        {score !== null && label && (
          <ValuationLabelBadge label={label} solid={label === "overpriced"} />
        )}
      </div>
      {score !== null && (
        <span data-kpi className="tnum text-kpi">
          {formatScore(score)}
        </span>
      )}
      <div
        role="meter"
        aria-label="Valuation score"
        aria-valuemin={MIN}
        aria-valuemax={MAX}
        aria-valuenow={score ?? undefined}
        aria-valuetext={valueText}
        className="flex flex-col gap-1"
      >
        <div className="relative h-3">
          <div
            className="grid h-full gap-0.5"
            style={{ gridTemplateColumns: widths.map((w) => `${w}fr`).join(" ") }}
          >
            {ZONES.map((zone) => {
              const active = score !== null && zone.label === label;
              return (
                <span
                  key={zone.label}
                  data-zone={zone.label}
                  data-active={active ? "true" : undefined}
                  className={cn("rounded-[2px] border", active ? zone.active : zone.idle)}
                />
              );
            })}
          </div>
          {score !== null && (
            <span
              data-marker
              aria-hidden="true"
              className="absolute -top-1.5 -ml-0.5 h-6 w-1 rounded-full bg-foreground shadow-[0_0_0_2px_var(--card)]"
              style={{ left: `${place(score)}%` }}
            />
          )}
        </div>
        <div
          aria-hidden="true"
          className="tnum relative h-4 text-[11px] leading-4 text-muted-foreground"
        >
          {ticks.map((tick, i) => (
            <span
              key={tick}
              data-tick
              className={cn(
                "absolute",
                i === 0 ? "" : i === ticks.length - 1 ? "-translate-x-full" : "-translate-x-1/2",
              )}
              style={{ left: `${place(tick)}%` }}
            >
              {formatScore(tick)}
            </span>
          ))}
        </div>
        <div className="flex justify-between text-[11px] leading-4 text-muted-foreground">
          <span>Very cheap</span>
          <span>Very expensive</span>
        </div>
      </div>
    </div>
  );
}

/**
 * The Settings variant (Settings-valuation .ep-gauge): the three bands sized by the label
 * thresholds being set, the scale at −100, the thresholds and +100, and a badge under each band.
 * No score or marker; decorative, since the threshold fields carry the values.
 */
export function ThresholdsGauge({
  thresholds,
  className,
}: {
  thresholds: { lower: number; upper: number };
  className?: string;
}) {
  const { lower, upper } = thresholds;
  const columns = [lower - MIN, upper - lower, MAX - upper].map((w) => `${w}fr`).join(" ");
  const ticks = [MIN, lower, upper, MAX].filter((t, i, all) => all.indexOf(t) === i);
  return (
    <div
      aria-hidden="true"
      data-slot="thresholds-gauge"
      className={cn("flex flex-col gap-1", className)}
    >
      <div className="grid h-3 gap-0.5" style={{ gridTemplateColumns: columns }}>
        {ZONES.map((zone) => (
          <span
            key={zone.label}
            data-zone={zone.label}
            className={cn("rounded-[2px] border", zone.idle)}
          />
        ))}
      </div>
      <div className="tnum relative h-4 text-[11px] leading-4 text-muted-foreground">
        {ticks.map((tick, i) => (
          <span
            key={tick}
            data-tick
            className={cn(
              "absolute",
              i === 0 ? "" : i === ticks.length - 1 ? "-translate-x-full" : "-translate-x-1/2",
            )}
            style={{ left: `${place(tick)}%` }}
          >
            {formatScore(tick)}
          </span>
        ))}
      </div>
      <div className="grid gap-0.5 justify-items-center" style={{ gridTemplateColumns: columns }}>
        {ZONES.map((zone) => (
          <ValuationLabelBadge key={zone.label} label={zone.label} />
        ))}
      </div>
    </div>
  );
}
