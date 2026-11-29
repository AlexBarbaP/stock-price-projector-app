import { Link } from "@tanstack/react-router";
import type { ProjectionResponse } from "@/api/generated";
import { AdviceNotice } from "@/components/AdviceNotice";
import { ValuationGauge } from "@/components/ValuationGauge";
import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { InfoTooltip } from "@/components/ui/tooltip";
import { formatDate, formatPrice, formatRatio, formatScore, formatSignedRatio } from "@/lib/format";
import { periodText, sourceName } from "./labels";

/** The Settings page opened on its Valuation section. */
export function ValuationSettingsLink({ className }: { className?: string }) {
  return (
    <Link to="/settings" search={{ section: "valuation" }} className={className}>
      Valuation settings
    </Link>
  );
}

/** "Valuation score" card: the gauge of the target source's score and what the score means. */
export function ScoreCard({ projection: p }: { projection: ProjectionResponse }) {
  const source = p.target_source;
  return (
    <Card aria-label="Valuation score" className="gap-3 p-5 lg:col-span-5">
      <ValuationGauge
        score={source.score}
        label={source.label}
        thresholds={p.thresholds}
        period={periodText(p)}
      />
      {source.score === null && (
        <p className="text-small text-muted-foreground">No score for this window.</p>
      )}
      <p className="mt-auto border-t border-border pt-3 text-xs text-muted-foreground">
        Score of the target source ({sourceName(p)}). Above {formatScore(p.thresholds.upper)} is
        overpriced: the price is high compared with its own history, a good moment to sell.
      </p>
    </Card>
  );
}

/** "+6,60% above" or "1,20% below": where the high target sits against the last close. */
function closeGap(ratio: string) {
  return ratio.trim().startsWith("-")
    ? { value: formatRatio(ratio.trim().slice(1), 2), word: "below" }
    : { value: formatSignedRatio(ratio, 2), word: "above" };
}

function LimitPrice({ projection: p }: { projection: ProjectionResponse }) {
  const t = p.target_source.targets;
  const ratio = p.target_source.high_vs_last_close;
  const last = p.history.at(-1);
  if (!t) {
    return <p className="text-small text-muted-foreground">No targets for this window.</p>;
  }
  const gap = ratio === null ? null : closeGap(ratio);
  return (
    <div className="flex items-stretch gap-6">
      <div className="flex min-w-0 flex-1 flex-col">
        <div className="flex flex-wrap items-baseline gap-3">
          <span className="tnum text-kpi">{formatPrice(t.high, p.currency)}</span>
          <span className="text-sm">
            by <b className="tnum font-semibold">{formatDate(p.window_end)}</b>
          </span>
        </div>
        {gap && last && (
          <p className="mt-0.5 text-small text-muted-foreground">
            The high target. <span className="tnum font-medium text-foreground">{gap.value}</span>{" "}
            {gap.word} the last close of {formatPrice(last.close, p.currency)} (
            {formatDate(p.last_price_date)}).
          </p>
        )}
      </div>
      <div className="flex gap-6 border-l border-border pl-6">
        {[
          { caption: "Fair", value: t.fair, help: "expected price" },
          { caption: "Low", value: t.low, help: "bad case" },
        ].map((stat) => (
          <div key={stat.caption} className="flex w-20 flex-col gap-0.5">
            <span className="text-caption text-muted-foreground">{stat.caption}</span>
            <b className="tnum text-lg font-semibold">{formatPrice(stat.value, p.currency)}</b>
            <span className="text-xs text-muted-foreground">{stat.help}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

/** "Suggested limit sell price" card: the high target, fair and low, and where they come from. */
export function LimitCard({ projection: p }: { projection: ProjectionResponse }) {
  return (
    <Card aria-label="Suggested limit sell price" className="gap-3.5 p-5 lg:col-span-7">
      <div className="flex items-center gap-1 text-caption text-muted-foreground">
        Suggested limit sell price
        <InfoTooltip label="What is the suggested limit sell price?">
          The high target of the target source. A limit sell order at this price fills if the price
          reaches the high before the end of the sell window.
        </InfoTooltip>
      </div>
      <LimitPrice projection={p} />
      <div className="flex items-center justify-between gap-2 border-t border-border pt-3 text-small">
        <span>
          <span className="text-muted-foreground">Target source:</span>{" "}
          <b className="font-semibold">{sourceName(p)}</b>
          {p.target_source.summary && (
            <span className="text-muted-foreground"> · {p.target_source.summary}</span>
          )}
        </span>
        <ValuationSettingsLink className="shrink-0 text-small underline" />
      </div>
      <AdviceNotice className="mt-auto" />
    </Card>
  );
}

/** The recalculating score card: content-shaped skeletons (Main l.99-107). */
export function ScoreCardSkeleton() {
  return (
    <Card aria-label="Valuation score" aria-busy="true" className="gap-3 p-5 lg:col-span-5">
      <div className="flex justify-between">
        <Skeleton className="h-3.5 w-[140px]" />
        <Skeleton className="h-6 w-[90px]" />
      </div>
      <Skeleton className="h-8 w-[72px]" />
      <Skeleton className="h-3 w-full" />
      <Skeleton className="h-2.5 w-full" />
      <Skeleton className="mt-5 h-[30px] w-full" />
    </Card>
  );
}

/** The recalculating limit card: skeletons, with the advice notice kept (Main l.130-137). */
export function LimitCardSkeleton() {
  return (
    <Card
      aria-label="Suggested limit sell price"
      aria-busy="true"
      className="gap-3.5 p-5 lg:col-span-7"
    >
      <div className="flex gap-6">
        <div className="flex flex-1 flex-col gap-2.5">
          <Skeleton className="h-3.5 w-[180px]" />
          <Skeleton className="h-8 w-[260px]" />
          <Skeleton className="h-3.5 w-[320px]" />
        </div>
        <div className="flex gap-6 border-l border-border pl-6">
          <Skeleton className="h-[52px] w-20" />
          <Skeleton className="h-[52px] w-20" />
        </div>
      </div>
      <Skeleton className="h-[18px] w-[70%]" />
      <AdviceNotice className="mt-auto" />
    </Card>
  );
}
