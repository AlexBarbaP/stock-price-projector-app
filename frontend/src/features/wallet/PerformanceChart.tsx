import { useEffect, useRef } from "react";
import type { PerformancePointResponse } from "@/api/generated";
import { euroAxisLabel } from "@/lib/echartsTheme";
import {
  formatAmount,
  formatDate,
  formatMoney,
  formatSignedMoney,
  formatSignedPercent,
} from "@/lib/format";
import { followMonthZoom, monthAxis } from "@/lib/monthAxis";
import { toPlainNumber } from "@/lib/plainNumber";
import { cssToken } from "@/lib/tokens";
import { useEchart } from "@/lib/useEchart";

export type Period = "6M" | "1Y" | "3Y" | "max";

const PERIOD_MONTHS: Record<Exclude<Period, "max">, number> = { "6M": 6, "1Y": 12, "3Y": 36 };

/** The plot's margins (Main design: plot x 72 to 960 of 1096, y 16 to 268, slider 316 to 348). */
const GRID = { left: 72, right: 136, top: 16, height: 252 };
const SLIDER = { top: 316, height: 32 };

const time = (isoDate: string) => Date.parse(isoDate);
const negative = (amount: string) => amount.startsWith("-");

/** The first day of the view a period shows: that many months before the last day, or the first day. */
export function periodStart(points: PerformancePointResponse[], period: Period): number {
  const first = time(points[0]?.date ?? "");
  const last = time(points.at(-1)?.date ?? "");
  if (period === "max") return first;
  const back = new Date(last);
  // Month arithmetic clamps the day: 31 Aug minus 6 months is 28 Feb, not the overflow into March.
  const month = back.getUTCMonth() - PERIOD_MONTHS[period];
  const daysThere = new Date(Date.UTC(back.getUTCFullYear(), month + 1, 0)).getUTCDate();
  const start = Date.UTC(back.getUTCFullYear(), month, Math.min(back.getUTCDate(), daysThere));
  return Math.max(first, start);
}

const swatch = (colour: string, width: number) =>
  `<svg width="14" height="8" viewBox="0 0 14 8" aria-hidden="true" style="flex:none"><line x1="0" y1="4" x2="14" y2="4" stroke="${colour}" stroke-width="${width}"/></svg>`;

const row = (label: string, amount: string, colour: string, width: number, top: number) =>
  `<div style="display:flex;justify-content:space-between;gap:12px;margin-top:${top}px"><span style="display:inline-flex;align-items:center;gap:6px">${swatch(colour, width)}${label}</span><span>${amount}</span></div>`;

/** The tooltip card for one day: every figure is the API's, only formatted. */
export function tooltipHtml(p: PerformancePointResponse): string {
  const pct = p.difference_pct === null ? "" : ` (${formatSignedPercent(p.difference_pct, 2)})`;
  const tone = negative(p.difference) ? cssToken("loss") : cssToken("gain");
  return (
    `<div style="font-weight:600">${formatDate(p.date)}</div>` +
    row("Portfolio value", formatMoney(p.value), cssToken("chart-1"), 2.25, 6) +
    row("Net invested", formatMoney(p.net_invested), cssToken("foreground"), 1.75, 2) +
    `<div style="display:flex;justify-content:space-between;gap:12px;margin-top:8px;padding-top:8px;border-top:1px solid ${cssToken("border")};font-weight:600"><span>Difference</span><span style="color:${tone}">${formatSignedMoney(p.difference)}${pct}</span></div>`
  );
}

/** The chart's description for assistive technology, from the first and last day. */
export function chartLabel(points: PerformancePointResponse[]): string {
  const first = points[0];
  const last = points.at(-1);
  if (!first || !last) return "Line chart of portfolio value and net invested";
  const sign = negative(last.difference) ? "minus" : "plus";
  const gap = formatAmount(last.difference.replace(/^-/, ""));
  return `Line chart of portfolio value and net invested, one point per day from ${formatDate(first.date)} to ${formatDate(last.date)}. On ${formatDate(last.date)} portfolio value is ${formatAmount(last.value)} euro and net invested is ${formatAmount(last.net_invested)} euro, a difference of ${sign} ${gap} euro. Use Show as table for every value.`;
}

/** A hidden line that only carries a stack or a fill. */
const hidden = {
  silent: true,
  symbol: "none",
  lineStyle: { opacity: 0 },
  tooltip: { show: false },
};

/** The gap's label at the right edge: the last difference and its percentage, in the gain or loss colour. */
function gapLabel(last: PerformancePointResponse) {
  const tone = negative(last.difference) ? cssToken("loss") : cssToken("gain");
  const pct = last.difference_pct === null ? "" : formatSignedPercent(last.difference_pct, 2);
  return {
    show: true,
    position: "middle",
    rotate: 0,
    align: "left",
    offset: [10, 0],
    rich: {
      amount: { color: tone, fontSize: 13, fontWeight: 600, lineHeight: 18 },
      pct: { color: cssToken("muted-foreground"), fontSize: 12, lineHeight: 16 },
    },
    formatter: () => `{amount|${formatSignedMoney(last.difference)}}\n{pct|${pct}}`,
  };
}

/** The whole ECharts option; drawing only, every figure comes from the API. */
export function performanceOption(points: PerformancePointResponse[], period: Period) {
  const last = points.at(-1);
  const view: [number, number] = [periodStart(points, period), time(last?.date ?? "")];
  const range: [number, number] = [time(points[0]?.date ?? ""), view[1]];
  const span = { startValue: view[0], endValue: view[1] };
  const line = (pick: (p: PerformancePointResponse) => string) =>
    points.map((p): [number, number] => [time(p.date), toPlainNumber(pick(p))]);
  const band = (pick: (p: PerformancePointResponse) => boolean) =>
    points.map((p): [number, number] => [
      time(p.date),
      pick(p) ? Math.abs(toPlainNumber(p.difference)) : 0,
    ]);
  const hover = (colour: string, width: number) => ({
    symbol: "circle",
    symbolSize: 9,
    showSymbol: false,
    itemStyle: { color: cssToken("card"), borderColor: colour, borderWidth: width },
  });
  const overview = { color: cssToken("muted-foreground"), width: 1, opacity: 0.6 };
  const chart1 = cssToken("chart-1");
  const ink = cssToken("foreground");
  const dot = (coord: [number, number], colour: string) => ({
    coord,
    itemStyle: { color: colour },
  });
  const lastValue = last ? toPlainNumber(last.value) : 0;
  const lastNet = last ? toPlainNumber(last.net_invested) : 0;
  const lastTime = time(last?.date ?? "");
  return {
    animation: false,
    useUTC: true,
    grid: GRID,
    tooltip: {
      trigger: "axis",
      confine: true,
      padding: [10, 12],
      extraCssText: `box-shadow:${cssToken("shadow-md")};border-radius:${cssToken("radius-md")};font-variant-numeric:tabular-nums;width:252px;font-size:13px;line-height:18px;`,
      axisPointer: {
        type: "line",
        lineStyle: { color: cssToken("muted-foreground"), width: 1, type: [3, 3] },
      },
      formatter: (params: { dataIndex: number } | { dataIndex: number }[]) => {
        const first = Array.isArray(params) ? params[0] : params;
        const point = first ? points[first.dataIndex] : undefined;
        return point ? tooltipHtml(point) : "";
      },
    },
    xAxis: monthAxis(range, view),
    yAxis: { type: "value", min: 0, axisLabel: { formatter: euroAxisLabel } },
    dataZoom: [
      { type: "inside", filterMode: "filter", ...span },
      {
        type: "slider",
        ...SLIDER,
        left: GRID.left,
        right: GRID.right,
        ...span,
        // A muted overview line of the value, in the selection too (the design has no blue tint).
        dataBackground: { lineStyle: overview, areaStyle: { opacity: 0 } },
        selectedDataBackground: { lineStyle: overview, areaStyle: { opacity: 0 } },
      },
    ],
    series: [
      {
        name: "Portfolio value",
        type: "line",
        z: 4,
        data: line((p) => p.value),
        lineStyle: { width: 2.25, color: chart1 },
        ...hover(chart1, 2.25),
        markPoint: {
          silent: true,
          animation: false,
          symbol: "circle",
          symbolSize: 7,
          label: { show: false },
          data: last ? [dot([lastTime, lastValue], chart1), dot([lastTime, lastNet], ink)] : [],
        },
        // The bracket between the last two values, with the gap labelled to its right.
        markLine: {
          silent: true,
          animation: false,
          symbol: "none",
          lineStyle: { color: cssToken("muted-foreground"), width: 1.25, type: "solid" },
          label: last ? gapLabel(last) : { show: false },
          data: last ? [[{ coord: [lastTime, lastValue] }, { coord: [lastTime, lastNet] }]] : [],
        },
      },
      {
        name: "Net invested",
        type: "line",
        z: 3,
        step: "end",
        data: line((p) => p.net_invested),
        lineStyle: { width: 1.75, color: ink, join: "miter" },
        ...hover(ink, 1.75),
      },
      // The gap between the lines: a hidden base on the lower line, then the gain and the loss
      // stacked on it. Which line is lower and how far apart they are come from the API's
      // difference; nothing is computed here.
      {
        name: "Lower line",
        type: "line",
        stack: "gap",
        step: "end",
        z: 1,
        data: points.map((p): [number, number] => [
          time(p.date),
          toPlainNumber(negative(p.difference) ? p.value : p.net_invested),
        ]),
        ...hidden,
      },
      {
        name: "Gain",
        type: "line",
        stack: "gap",
        step: "end",
        z: 1,
        data: band((p) => !negative(p.difference)),
        areaStyle: { color: cssToken("gain"), opacity: 0.16 },
        ...hidden,
      },
      {
        name: "Loss",
        type: "line",
        stack: "gap",
        step: "end",
        z: 1,
        data: band((p) => negative(p.difference)),
        areaStyle: { color: cssToken("loss"), opacity: 0.16 },
        ...hidden,
      },
    ],
  };
}

function LegendSwatch({ tone, label }: { tone: "gain" | "loss"; label: string }) {
  return (
    <span className="inline-flex items-center gap-1.5">
      <span
        aria-hidden="true"
        className={
          tone === "gain"
            ? "h-2.5 w-3.5 rounded-sm border border-gain bg-gain/18"
            : "h-2.5 w-3.5 rounded-sm border border-loss bg-loss/18"
        }
      />
      {label}
    </span>
  );
}

/** D07: Portfolio value and Net invested with the gap between them, a zoom slider and the period. */
export default function PerformanceChart({
  points,
  period,
  zoomKey = 0,
}: {
  points: PerformancePointResponse[];
  period: Period;
  /** Changes on every press of a period button, so the pressed period's zoom is drawn again. */
  zoomKey?: number;
}) {
  const host = useRef<HTMLDivElement>(null);
  const chart = useEchart(host);

  useEffect(() => {
    const instance = chart.current;
    if (!instance) return;
    instance.setOption(performanceOption(points, period));
    const first = points[0];
    const last = points.at(-1);
    if (!first || !last) return;
    return followMonthZoom(instance, [time(first.date), time(last.date)]);
  }, [points, period, zoomKey, chart]);

  const first = points[0];
  const last = points.at(-1);
  return (
    <div>
      <div className="mb-1 flex flex-wrap items-center justify-end gap-4 text-caption text-muted-foreground">
        <LegendSwatch tone="gain" label="Value above net invested (gain)" />
        <LegendSwatch tone="loss" label="Value below net invested (loss)" />
      </div>
      <div ref={host} role="img" aria-label={chartLabel(points)} className="h-[348px] w-full" />
      {first && last && (
        <div
          className="tnum grid grid-cols-[auto_1fr_auto] gap-4 text-caption text-muted-foreground"
          style={{ paddingLeft: GRID.left, paddingRight: GRID.right }}
        >
          <span>{formatDate(first.date)}</span>
          <span className="text-center">Drag the handles or use the period buttons to zoom</span>
          <span>{formatDate(last.date)}</span>
        </div>
      )}
    </div>
  );
}
