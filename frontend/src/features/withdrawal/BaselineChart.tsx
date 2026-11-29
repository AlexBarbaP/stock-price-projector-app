import { useEffect, useRef } from "react";
import type { BaselineYearResponse } from "@/api/generated";
import { euroAxisLabel } from "@/lib/echartsTheme";
import { formatSignedMoney } from "@/lib/format";
import { toPlainNumber } from "@/lib/plainNumber";
import { cssToken } from "@/lib/tokens";
import { useEchart } from "@/lib/useEchart";
import { monthName } from "./text";

/** A year with no comparison has a null difference: no bar, never a zero one. */
const plainOrNull = (value: string | null) => (value === null ? null : toPlainNumber(value));

const isPartial = (y: BaselineYearResponse) => y.last_month < 12;

/** "2025", or "2026 (Jan–Nov)" for the year in progress. */
const axisLabel = (y: BaselineYearResponse) =>
  isPartial(y)
    ? `${y.year} (${monthName(y.first_month)}–${monthName(y.last_month)})`
    : String(y.year);

/** D09 Main: the difference against the baseline per year in chart-5; the year in progress hatched. */
export default function BaselineChart({ years }: { years: BaselineYearResponse[] }) {
  const host = useRef<HTMLDivElement>(null);
  const chart = useEchart(host);

  useEffect(() => {
    // Oldest year first; every figure is the API's total, only formatted.
    const ordered = [...years].reverse();
    const bar = cssToken("chart-5");
    const hatched = {
      color: cssToken("card"),
      borderColor: bar,
      borderWidth: 1,
      decal: {
        symbol: "rect",
        symbolSize: 1,
        rotation: Math.PI / 4,
        dashArrayX: [1, 0],
        dashArrayY: [2, 3],
        color: bar,
      },
    };
    chart.current?.setOption({
      animation: false,
      grid: { left: 72, right: 24, top: 32, bottom: 32 },
      tooltip: {
        trigger: "axis",
        valueFormatter: (value: number) => formatSignedMoney(String(value)),
      },
      xAxis: { type: "category", data: ordered.map(axisLabel) },
      yAxis: { type: "value", axisLabel: { formatter: euroAxisLabel } },
      series: [
        {
          name: "Difference",
          type: "bar",
          barMaxWidth: 80,
          itemStyle: { color: bar },
          label: {
            show: true,
            position: "top",
            color: cssToken("foreground"),
            fontWeight: 600,
            formatter: ({ dataIndex }: { dataIndex: number }) => {
              const difference = ordered[dataIndex]?.totals.difference ?? null;
              return difference === null ? "" : formatSignedMoney(difference);
            },
          },
          data: ordered.map((y) => ({
            value: plainOrNull(y.totals.difference),
            ...(isPartial(y) ? { itemStyle: hatched } : { itemStyle: { color: bar } }),
          })),
        },
      ],
    });
  }, [years, chart]);

  return (
    <div
      ref={host}
      role="img"
      aria-label="Difference in proceeds against the baseline, per year"
      className="h-64 w-full"
    />
  );
}
