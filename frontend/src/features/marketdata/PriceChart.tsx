import { CanvasRenderer } from "echarts/renderers";
import { LineChart } from "echarts/charts";
import { DataZoomComponent, GridComponent, TooltipComponent } from "echarts/components";
import { init, use as registerEcharts, type ECharts } from "echarts/core";
import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { formatDate, formatPrice } from "@/lib/format";

registerEcharts([LineChart, GridComponent, TooltipComponent, DataZoomComponent, CanvasRenderer]);

export type PriceChartProps = {
  /** ISO dates, oldest first, as the API sends them. */
  dates: string[];
  /** Decimal strings, one per date. */
  closes: string[];
  name: string;
};

const PRESETS = [
  { label: "1Y", years: 1 },
  { label: "5Y", years: 5 },
  { label: "Max", years: null },
] as const;
const TABLE_ROWS = 30;

/** First date of a preset window ending at the last date; null means the whole history. */
function windowStart(dates: string[], years: number | null): string | null {
  const last = dates.at(-1);
  if (years === null || last === undefined) return null;
  const from = `${Number(last.slice(0, 4)) - years}${last.slice(4)}`;
  return dates.find((d) => d >= from) ?? dates[0] ?? null;
}

/** Wraps ECharts on a canvas: one canvas for any number of points, zoom slider plus presets. */
export default function PriceChart({ dates, closes, name }: PriceChartProps) {
  const host = useRef<HTMLDivElement>(null);
  const chart = useRef<ECharts | null>(null);
  const [table, setTable] = useState(false);

  useEffect(() => {
    if (!host.current) return;
    const instance = init(host.current, undefined, { renderer: "canvas" });
    chart.current = instance;
    const onResize = () => instance.resize();
    window.addEventListener("resize", onResize);
    return () => {
      window.removeEventListener("resize", onResize);
      instance.dispose();
      chart.current = null;
    };
  }, []);

  useEffect(() => {
    chart.current?.setOption({
      animation: false,
      grid: { left: 64, right: 24, top: 24, bottom: 72 },
      tooltip: {
        trigger: "axis",
        valueFormatter: (value: number) => formatPrice(String(value)),
      },
      xAxis: { type: "category", data: dates, boundaryGap: false },
      yAxis: { type: "value", scale: true },
      dataZoom: [
        { type: "inside", filterMode: "filter" },
        { type: "slider", height: 24, bottom: 16 },
      ],
      series: [
        {
          name,
          type: "line",
          data: closes.map(Number),
          showSymbol: false,
          sampling: "lttb",
          lineStyle: { width: 1.5 },
        },
      ],
    });
  }, [dates, closes, name]);

  const applyPreset = (years: number | null) => {
    const start = windowStart(dates, years) ?? dates[0];
    const end = dates.at(-1);
    if (start === undefined || end === undefined) return;
    chart.current?.dispatchAction({ type: "dataZoom", startValue: start, endValue: end });
  };

  const recent = dates.slice(-TABLE_ROWS).map((d, i, all) => ({
    date: d,
    close: closes[dates.length - all.length + i] ?? "",
  }));

  return (
    <section aria-label={`Price history of ${name}`} className="flex flex-col gap-2">
      <div className="flex items-center gap-2">
        <div role="group" aria-label="Range" className="flex gap-1">
          {PRESETS.map((p) => (
            <Button key={p.label} variant="outline" onClick={() => applyPreset(p.years)}>
              {p.label}
            </Button>
          ))}
        </div>
        <Button
          variant="secondary"

          aria-pressed={table}
          className="ml-auto"
          onClick={() => setTable((v) => !v)}
        >
          {table ? "Show chart" : "Show as table"}
        </Button>
      </div>
      <div
        ref={host}
        role="img"
        aria-label={`Price history chart of ${name}`}
        className="h-96 w-full"
        hidden={table}
      />
      {table && (
        <table className="w-full text-sm">
          <caption className="sr-only">Most recent closing prices of {name}</caption>
          <thead>
            <tr className="border-b text-left">
              <th className="py-1">Date</th>
              <th className="py-1 text-right">Close</th>
            </tr>
          </thead>
          <tbody>
            {recent.map((r) => (
              <tr key={r.date} className="border-b last:border-0">
                <td className="py-1">{formatDate(r.date)}</td>
                <td className="py-1 text-right tabular-nums">{formatPrice(r.close)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
