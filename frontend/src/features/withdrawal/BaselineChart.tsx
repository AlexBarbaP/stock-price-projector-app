import { useEffect, useRef } from "react";
import type { BaselineYearResponse } from "@/api/generated";
import { formatMoney } from "@/lib/format";
import { euroAxisLabel } from "@/lib/echartsTheme";
import { cssToken } from "@/lib/tokens";
import { useEchart } from "@/lib/useEchart";
import { toPlainNumber } from "@/lib/plainNumber";

/** A year with no comparison has null totals: no bar, never a zero one. */
const plainOrNull = (value: string | null) => (value === null ? null : toPlainNumber(value));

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
      yAxis: { type: "value", axisLabel: { formatter: euroAxisLabel } },
      series: [
        {
          name: "Actual proceeds",
          type: "bar",
          itemStyle: { color: cssToken("chart-5") },
          data: ordered.map((y) => plainOrNull(y.totals.actual_proceeds)),
        },
        {
          name: "Baseline proceeds",
          type: "bar",
          itemStyle: { color: cssToken("chart-axis") },
          data: ordered.map((y) => plainOrNull(y.totals.baseline_proceeds)),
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
