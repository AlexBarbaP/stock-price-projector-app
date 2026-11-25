import { CanvasRenderer } from "echarts/renderers";
import { LineChart } from "echarts/charts";
import {
  DataZoomComponent,
  GridComponent,
  TooltipComponent,
  LegendComponent,
} from "echarts/components";
import { init, use as registerEcharts, type ECharts } from "echarts/core";
import { useEffect, useRef } from "react";
import type { PerformancePointResponse } from "@/api/generated";
import { formatDate, formatMoney, formatSignedMoney, formatSignedPercent } from "@/lib/format";

registerEcharts([
  LineChart,
  GridComponent,
  TooltipComponent,
  DataZoomComponent,
  LegendComponent,
  CanvasRenderer,
]);

/** The tooltip text for one day: every figure is the API's, only formatted. */
export function tooltipText(p: PerformancePointResponse): string {
  const pct = p.difference_pct === null ? "" : ` (${formatSignedPercent(p.difference_pct)})`;
  return [
    formatDate(p.date),
    `Portfolio value: ${formatMoney(p.value)}`,
    `Net invested: ${formatMoney(p.net_invested)}`,
    `Difference: ${formatSignedMoney(p.difference)}${pct}`,
  ].join("<br/>");
}

/** D07: Portfolio value and Net invested on one canvas, with a zoom slider. */
export default function PerformanceChart({ points }: { points: PerformancePointResponse[] }) {
  const host = useRef<HTMLDivElement>(null);
  const chart = useRef<ECharts | null>(null);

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
      grid: { left: 72, right: 24, top: 40, bottom: 72 },
      legend: { top: 0 },
      tooltip: {
        trigger: "axis",
        formatter: (params: { dataIndex: number } | { dataIndex: number }[]) => {
          const first = Array.isArray(params) ? params[0] : params;
          const point = first ? points[first.dataIndex] : undefined;
          return point ? tooltipText(point) : "";
        },
      },
      xAxis: { type: "category", data: points.map((p) => p.date), boundaryGap: false },
      yAxis: { type: "value", scale: true },
      dataZoom: [
        { type: "inside", filterMode: "filter" },
        { type: "slider", height: 24, bottom: 16 },
      ],
      series: [
        {
          name: "Portfolio value",
          type: "line",
          data: points.map((p) => Number(p.value)),
          showSymbol: false,
          sampling: "lttb",
          lineStyle: { width: 1.5 },
        },
        {
          name: "Net invested",
          type: "line",
          data: points.map((p) => Number(p.net_invested)),
          showSymbol: false,
          sampling: "lttb",
          lineStyle: { width: 1.5, type: "dashed" },
        },
      ],
    });
  }, [points]);

  return (
    <div
      ref={host}
      role="img"
      aria-label="Portfolio value and Net invested over time"
      className="h-80 w-full"
    />
  );
}
