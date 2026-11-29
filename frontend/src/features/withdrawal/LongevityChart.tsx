import { CustomChart } from "echarts/charts";
import { use as registerEcharts } from "echarts/core";
import { useEffect, useRef } from "react";
import type { LongevityResponse, ProjectedLifetimeResponse } from "@/api/generated";
import { formatMoney, formatMoneyCompact, formatWholeYears } from "@/lib/format";
import { toPlainNumber } from "@/lib/plainNumber";
import { cssToken } from "@/lib/tokens";
import { useEchart } from "@/lib/useEchart";

registerEcharts([CustomChart]);

/** Which series the legend chips leave on. */
export type ChartSeries = { median: boolean; band: boolean };

type Point = [number, number];

/** Where a projection runs out ("19 y"), or nothing when it outlasts the horizon or has no year. */
function endMarker(lifetime: ProjectedLifetimeResponse | null, filled: boolean, color: string) {
  if (!lifetime || lifetime.beyond_horizon || lifetime.until_year == null) return undefined;
  return {
    symbol: "circle",
    symbolSize: 9,
    data: [
      {
        coord: [lifetime.until_year, 0],
        label: {
          formatter: `${formatWholeYears(lifetime.years)} y`,
          position: "top",
          fontWeight: 600,
          color: cssToken("foreground"),
        },
        itemStyle: {
          color: filled ? color : cssToken("card"),
          borderColor: color,
          borderWidth: 1.5,
        },
      },
    ],
  };
}

/**
 * D09 Main: the fan of projected portfolio value, the 10th to 90th percentile band around the
 * median. Every point is the API's percentile for that year, counted in full years from the
 * current month; only formatted and drawn here.
 */
export default function LongevityChart({
  data,
  shown,
}: {
  data: LongevityResponse;
  shown: ChartSeries;
}) {
  const host = useRef<HTMLDivElement>(null);
  const chart = useEchart(host);

  useEffect(() => {
    const percentiles = data.percentiles ?? [];
    const at = (pick: "p10" | "p50" | "p90"): Point[] =>
      percentiles.map((p) => [p.year, toPlainNumber(p[pick])]);
    const upper = at("p90");
    const lower = at("p10");
    const first = percentiles[0]?.year;
    const orange = cssToken("model-monte-carlo");
    const foreground = cssToken("foreground");
    const series: object[] = [];
    if (shown.band) {
      series.push({
        name: "10th–90th percentile",
        type: "custom",
        silent: true,
        z: 1,
        tooltip: { show: false },
        data: [0],
        renderItem: (_params: unknown, api: { coord: (point: Point) => Point }) => ({
          type: "polygon",
          shape: { points: [...upper, ...[...lower].reverse()].map((p) => api.coord(p)) },
          style: { fill: orange, opacity: 0.18 },
        }),
      });
      series.push({
        name: "10th percentile",
        type: "line",
        z: 3,
        data: lower,
        lineStyle: { type: "dashed", width: 1.5, color: orange },
        itemStyle: { color: orange },
        markPoint: endMarker(data.pessimistic, false, orange),
      });
    }
    // Always drawn, without a line: it keeps the axis tall enough for the 90th percentile and
    // carries the "Today" marker whichever chips are on.
    series.push({
      name: "90th percentile",
      type: "line",
      z: 1,
      data: upper,
      lineStyle: { opacity: 0 },
      itemStyle: { opacity: 0 },
      markLine:
        first === undefined
          ? undefined
          : {
              silent: true,
              symbol: "none",
              lineStyle: { type: "dashed", color: cssToken("muted-foreground"), width: 1 },
              label: { formatter: "Today", position: "end", rotate: 0 },
              data: [{ xAxis: first }],
            },
    });
    if (shown.median) {
      series.push({
        name: "Median",
        type: "line",
        z: 4,
        data: at("p50"),
        lineStyle: { width: 2, color: foreground },
        itemStyle: { color: foreground },
        markPoint: endMarker(data.median, true, foreground),
      });
    }
    chart.current?.setOption(
      {
        animation: false,
        grid: { left: 72, right: 24, top: 32, bottom: 56 },
        tooltip: {
          trigger: "axis",
          valueFormatter: (value: number) => formatMoney(String(value)),
        },
        xAxis: {
          type: "value",
          min: first,
          max: percentiles[percentiles.length - 1]?.year,
          name: "Years counted from this month",
          nameLocation: "middle",
          nameGap: 30,
          axisLabel: { formatter: (value: number) => String(value) },
        },
        yAxis: {
          type: "value",
          axisLabel: { formatter: (value: number) => formatMoneyCompact(String(value)) },
        },
        series,
      },
      true,
    );
  }, [data, shown, chart]);

  return (
    <div
      ref={host}
      role="img"
      aria-label="Projected portfolio value over the years: median and 10th to 90th percentile"
      className="h-64 w-full"
    />
  );
}
