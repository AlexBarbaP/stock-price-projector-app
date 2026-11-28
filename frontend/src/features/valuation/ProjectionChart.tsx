import { LineChart } from "echarts/charts";
import { GridComponent, MarkLineComponent, TooltipComponent } from "echarts/components";
import { use as registerEcharts } from "echarts/core";
import { CanvasRenderer } from "echarts/renderers";
import { useEffect, useRef } from "react";
import type { BandResponse, HistoryPointResponse, ModelId } from "@/api/generated";
import { formatPrice } from "@/lib/format";
import { useEchart } from "@/lib/useEchart";
import { cssToken } from "@/lib/tokens";
import { MODEL_TOKEN } from "./labels";
import { toPlainNumber } from "@/lib/plainNumber";

registerEcharts([LineChart, GridComponent, MarkLineComponent, TooltipComponent, CanvasRenderer]);

export type ProjectionChartProps = {
  history: HistoryPointResponse[];
  bands: BandResponse[];
  /** Models switched off in the legend. */
  hidden: ModelId[];
  modelNames: Record<string, string>;
};

const TARGET = "Target source";

function bandSeries(band: BandResponse, name: string, colour: string, emphasised: boolean) {
  const at = (value: string) => [
    [band.start_date, toPlainNumber(band.start_price)],
    [band.end_date, toPlainNumber(value)],
  ];
  const stack = `band-${name}`;
  const width = emphasised ? 2.5 : 1;
  const common = { type: "line", showSymbol: false, silent: true } as const;
  return [
    {
      ...common,
      name: `${name} low`,
      stack,
      data: at(band.low),
      lineStyle: { width, color: colour },
      itemStyle: { color: colour },
    },
    {
      ...common,
      name: `${name} range`,
      stack,
      // Stacked on the low line: the height of the low-high band. Drawing only.
      data: [
        [band.start_date, 0],
        [band.end_date, toPlainNumber(band.high) - toPlainNumber(band.low)],
      ],
      lineStyle: { width, color: colour },
      areaStyle: { color: colour, opacity: emphasised ? 0.28 : 0.12 },
      itemStyle: { color: colour },
      tooltip: { show: false },
    },
    {
      ...common,
      name: `${name} fair`,
      data: at(band.fair),
      lineStyle: { width, color: colour, type: "dashed" },
      itemStyle: { color: colour },
    },
  ];
}

/** Price history and the per-model low / fair / high bands to the end of the window, on canvas. */
export default function ProjectionChart({
  history,
  bands,
  hidden,
  modelNames,
}: ProjectionChartProps) {
  const host = useRef<HTMLDivElement>(null);
  const chart = useEchart(host);

  useEffect(() => {
    const series: object[] = [
      {
        name: "Price",
        type: "line",
        data: history.map((p) => [p.date, toPlainNumber(p.close)]),
        showSymbol: false,
        sampling: "lttb",
        lineStyle: { width: 1.5, color: cssToken("chart-price") },
        itemStyle: { color: cssToken("chart-price") },
        // D08 "today" marker: the last price date, where the history ends and the bands start.
        markLine: {
          silent: true,
          symbol: "none",
          lineStyle: { color: cssToken("chart-today"), type: "dotted" },
          label: { formatter: "Today" },
          data: history.length > 0 ? [{ xAxis: history[history.length - 1].date }] : [],
        },
      },
    ];
    for (const band of bands) {
      if (band.model === null) {
        series.push(...bandSeries(band, TARGET, cssToken("target-source"), true));
      } else if (!hidden.includes(band.model)) {
        series.push(
          ...bandSeries(
            band,
            modelNames[band.model] ?? band.model,
            cssToken(MODEL_TOKEN[band.model]),
            false,
          ),
        );
      }
    }
    chart.current?.setOption(
      {
        animation: false,
        grid: { left: 64, right: 24, top: 24, bottom: 32 },
        tooltip: {
          trigger: "axis",
          valueFormatter: (value: number) => formatPrice(String(value)),
        },
        xAxis: { type: "time" },
        yAxis: { type: "value", scale: true },
        series,
      },
      true,
    );
  }, [history, bands, hidden, modelNames, chart]);

  return (
    <div
      ref={host}
      role="img"
      aria-label="Price history with projected low, fair and high bands"
      className="h-96 w-full"
    />
  );
}
