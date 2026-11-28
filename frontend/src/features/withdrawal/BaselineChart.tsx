import { BarChart } from "echarts/charts";
import { GridComponent, LegendComponent, TooltipComponent } from "echarts/components";
import { use as registerEcharts } from "echarts/core";
import { CanvasRenderer } from "echarts/renderers";
import { useEffect, useRef } from "react";
import type { BaselineYearResponse } from "@/api/generated";
import { formatMoney } from "@/lib/format";
import { useEchart } from "@/lib/useEchart";
import { toPlainNumber } from "@/lib/plainNumber";

registerEcharts([BarChart, GridComponent, TooltipComponent, LegendComponent, CanvasRenderer]);

/** Oldest year first on the axis; every figure is the API's total, only formatted. */
export default function BaselineChart({ years }: { years: BaselineYearResponse[] }) {
  const host = useRef<HTMLDivElement>(null);
  const chart = useEchart(host);

  useEffect(() => {
    const ordered = [...years].reverse();
    chart.current?.setOption({
      animation: false,
      grid: { left: 80, right: 24, top: 40, bottom: 32 },
      legend: { top: 0 },
      tooltip: {
        trigger: "axis",
        valueFormatter: (value: number) => formatMoney(String(value)),
      },
      xAxis: { type: "category", data: ordered.map((y) => String(y.year)) },
      yAxis: { type: "value" },
      series: [
        {
          name: "Actual proceeds",
          type: "bar",
          data: ordered.map((y) => toPlainNumber(y.totals.actual_proceeds)),
        },
        {
          name: "Baseline proceeds",
          type: "bar",
          data: ordered.map((y) => toPlainNumber(y.totals.baseline_proceeds)),
        },
      ],
    });
  }, [years, chart]);

  return (
    <div
      ref={host}
      role="img"
      aria-label="Actual and baseline proceeds per year"
      className="h-64 w-full"
    />
  );
}
