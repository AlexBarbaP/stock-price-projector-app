import type { ProjectionResponse } from "@/api/generated";
import { formatDate, formatPrice } from "@/lib/format";
import { ValuationLabelBadge } from "@/components/ValuationLabelBadge";
import { formatScore, LABEL_TEXT, sourceName } from "./labels";

/** Gauge from -100 to +100 with ticks at the stored Label thresholds (presentation only). */
function Gauge({
  score,
  label,
  thresholds,
}: {
  score: number | null;
  label: string;
  thresholds: ProjectionResponse["thresholds"];
}) {
  const at = (value: number) => `${(value + 100) / 2}%`;
  return (
    <div className="flex flex-col gap-2">
      <div
        role="meter"
        aria-label="Valuation score"
        aria-valuemin={-100}
        aria-valuemax={100}
        aria-valuenow={score ?? undefined}
        aria-valuetext={score === null ? "No score" : `${formatScore(score)} ${label}`}
        className="relative h-3 w-64 rounded-full bg-gradient-to-r from-valuation-underpriced-subtle via-valuation-on-price-subtle to-valuation-overpriced-subtle"
      >
        {[thresholds.lower, thresholds.upper].map((value, i) => (
          <span
            key={i}
            data-testid="gauge-threshold"
            className="absolute inset-y-0 w-px bg-foreground/40"
            style={{ left: at(value) }}
          />
        ))}
        {score !== null && (
          <span
            className="absolute -top-1 h-5 w-1.5 -translate-x-1/2 rounded bg-foreground"
            style={{ left: at(score) }}
          />
        )}
      </div>
      <div className="flex w-64 justify-between text-xs text-muted-foreground">
        <span>{"−"}100 cheap</span>
        <span>
          {formatScore(thresholds.lower)} · {formatScore(thresholds.upper)}
        </span>
        <span>+100 expensive</span>
      </div>
    </div>
  );
}

/** D08 summary strip: gauge and label, the suggested limit sell price, fair and low. */
export function ValuationSummary({ projection: p }: { projection: ProjectionResponse }) {
  const t = p.target_source.targets;
  const label = p.target_source.label ? LABEL_TEXT[p.target_source.label] : "No label";
  return (
    <section
      aria-label="Valuation summary"
      className="flex flex-wrap items-center gap-10 rounded-lg border bg-card p-4"
    >
      <div className="flex flex-col gap-2">
        <p className="text-2xl font-semibold">
          {p.target_source.label ? (
            <ValuationLabelBadge label={p.target_source.label} className="text-xl" />
          ) : (
            label
          )}
          {p.target_source.score !== null && (
            <span className="ml-2 text-base font-normal tabular-nums">
              {formatScore(p.target_source.score)}
            </span>
          )}
        </p>
        <Gauge score={p.target_source.score} label={label} thresholds={p.thresholds} />
      </div>
      <div className="flex flex-col gap-1">
        <p className="text-sm text-muted-foreground">Suggested limit sell price</p>
        {t ? (
          <>
            <p className="text-3xl font-semibold tabular-nums">{formatPrice(t.high)}</p>
            <p className="text-sm">by {formatDate(p.window_end)}</p>
            <p className="text-sm text-muted-foreground tabular-nums">
              Fair {formatPrice(t.fair)} · Low {formatPrice(t.low)}
            </p>
          </>
        ) : (
          <p className="text-sm">No targets for this window</p>
        )}
        <p className="text-xs text-muted-foreground">{sourceName(p)}</p>
      </div>
    </section>
  );
}
