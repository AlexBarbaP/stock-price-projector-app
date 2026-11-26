import { LineChart } from "echarts/charts";
import { GridComponent, LegendComponent, TooltipComponent } from "echarts/components";
import { use as registerEcharts } from "echarts/core";
import { CanvasRenderer } from "echarts/renderers";
import { useEffect, useRef } from "react";
import type { LifetimeSnapshotItem } from "@/api/generated";
import { formatYears } from "@/lib/format";
import { useEchart } from "@/lib/useEchart";

registerEcharts([LineChart, GridComponent, TooltipComponent, LegendComponent, CanvasRenderer]);

/** Oldest year first on the axis; every figure is the API's years, only formatted. */
export default function LongevityChart({ snapshots }: { snapshots: LifetimeSnapshotItem[] }) {
  const host = useRef<HTMLDivElement>(null);
  const chart = useEchart(host);

  useEffect(() => {
    const ordered = [...snapshots].reverse();
    chart.current?.setOption({
      animation: false,
      grid: { left: 48, right: 24, top: 40, bottom: 32 },
      legend: { top: 0 },
      tooltip: {
        trigger: "axis",
        valueFormatter: (value: number) => `${formatYears(String(value))} years`,
      },
      xAxis: { type: "category", data: ordered.map((s) => String(s.year)) },
      yAxis: { type: "value", name: "Years" },
      series: [
        { name: "Median", type: "line", data: ordered.map((s) => Number(s.median.years)) },
        {
          name: "Pessimistic",
          type: "line",
          data: ordered.map((s) => Number(s.pessimistic.years)),
        },
      ],
    });
  }, [snapshots, chart]);

  return (
    <div
      ref={host}
      role="img"
      aria-label="Median and pessimistic years the portfolio lasts, per year"
      className="h-64 w-full"
    />
  );
}
