import { useEffect, useRef } from "react";
import { formatDate } from "@/lib/format";
import { useEchart } from "@/lib/useEchart";
import { followZoom, projectionOption, type ProjectionInput } from "./projectionOption";

export type ProjectionChartProps = ProjectionInput & {
  /** The accessible description of the chart. */
  label: string;
  className?: string;
};

/**
 * "Price and targets": the price over the analysis period and the low / fair / high bands per
 * model to the end of the sell window, the target source strongest, with a zoom slider.
 */
export default function ProjectionChart({
  label,
  history,
  bands,
  hidden,
  windowEnd,
  periodStart,
  targetName,
  modelNames,
  currency,
  className,
}: ProjectionChartProps) {
  const host = useRef<HTMLDivElement>(null);
  const chart = useEchart(host);
  useEffect(() => {
    const instance = chart.current;
    if (!instance) return;
    const input = {
      history,
      bands,
      hidden,
      windowEnd,
      periodStart,
      targetName,
      modelNames,
      currency,
    };
    instance.setOption(projectionOption(input), true);
    return followZoom(instance, input);
  }, [history, bands, hidden, windowEnd, periodStart, targetName, modelNames, currency, chart]);

  return (
    <div className="flex flex-col gap-1">
      <div ref={host} role="img" aria-label={label} className={className} />
      <div className="tnum flex justify-between pr-[112px] pl-14 text-[11px] text-muted-foreground">
        <span>{formatDate(periodStart)}</span>
        <span>{formatDate(windowEnd)}</span>
      </div>
    </div>
  );
}
