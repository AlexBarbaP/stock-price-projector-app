import { useEffect, useRef } from "react";
import type { BandResponse, HistoryPointResponse, ModelId } from "@/api/generated";
import { formatDate, formatMonth, formatMonthName, formatPrice } from "@/lib/format";
import { priceAxisLabel } from "@/lib/echartsTheme";
import { useEchart } from "@/lib/useEchart";
import { cssToken } from "@/lib/tokens";
import { toPlainNumber } from "@/lib/plainNumber";
import { MODEL_NAME, MODEL_TOKEN, TARGET_TOKEN } from "./labels";

export type ProjectionChartProps = {
  /** The accessible description of the chart. */
  label: string;
  history: HistoryPointResponse[];
  bands: BandResponse[];
  /** Models switched off in the legend. */
  hidden: ModelId[];
  /** The end of the sell window (ISO date). */
  windowEnd: string;
  /** The start of the analysis period (ISO date). */
  periodStart: string;
  /** The target source's name, for its series. */
  targetName: string;
  currency: string;
  className?: string;
};

/** The fair-line dash of each model (Main script l.318-322); the target source uses 8 4. */
const DASH: Record<ModelId, number[]> = {
  trend_channel: [6, 4],
  monte_carlo: [2, 3],
  record_high: [10, 3, 2, 3],
  technical: [4, 2],
};

const DAY = 86_400_000;
/** At least three months of history stay in the first view (Main script l.403). */
const MIN_HISTORY = 91 * DAY;
const FAN_STEPS = 20;

/** An ISO date as a UTC timestamp; the chart runs in UTC so a date never shifts a day. */
const at = (isoDate: string) => Date.parse(isoDate);

/** The ISO date of a UTC timestamp, for the shared date formats. */
const isoOf = (time: number) => new Date(time).toISOString().slice(0, 10);

/**
 * A band edge from today's close to its end value along √time (Main script l.436-439): drawing
 * only, the API gives both ends.
 */
function fan(band: BandResponse, end: string): [number, number][] {
  const t0 = at(band.start_date);
  const t1 = at(band.end_date);
  const from = toPlainNumber(band.start_price);
  const to = toPlainNumber(end);
  return Array.from({ length: FAN_STEPS + 1 }, (_, i) => {
    const s = i / FAN_STEPS;
    return [t0 + (t1 - t0) * s, from + (to - from) * Math.sqrt(s)];
  });
}

type BandStyle = {
  name: string;
  colour: string;
  fill: number;
  edgeWidth: number;
  edgeOpacity: number;
  fairWidth: number;
  dash: number[];
  /** The target source writes High, Fair and Low at the right end. */
  endLabels: boolean;
};

function bandSeries(band: BandResponse, style: BandStyle, currency: string) {
  const { name, colour } = style;
  const common = { type: "line", showSymbol: false, silent: true } as const;
  const edge = { width: style.edgeWidth, opacity: style.edgeOpacity, color: colour };
  const endLabel = (word: string, value: string, weight: number) =>
    style.endLabels
      ? {
          endLabel: {
            show: true,
            formatter: () => `${word} ${formatPrice(value, currency)}`,
            color: cssToken("foreground"),
            fontSize: 12,
            fontWeight: weight,
            distance: 10,
          },
        }
      : {};
  const low = fan(band, band.low);
  const high = fan(band, band.high);
  const stack = `band-${name}`;
  return [
    {
      ...common,
      name: `${name} low`,
      stack,
      data: low,
      lineStyle: edge,
      ...endLabel("Low", band.low, 400),
    },
    {
      ...common,
      name: `${name} range`,
      stack,
      // Stacked on the low edge: the band's height. Drawing only.
      data: high.map(([t, v], i) => [t, v - (low[i]?.[1] ?? v)]),
      lineStyle: { width: 0, opacity: 0 },
      areaStyle: { color: colour, opacity: style.fill },
      tooltip: { show: false },
    },
    {
      ...common,
      name: `${name} high`,
      data: high,
      lineStyle: edge,
      ...endLabel("High", band.high, 600),
    },
    {
      ...common,
      name: `${name} fair`,
      data: fan(band, band.fair),
      lineStyle: { width: style.fairWidth, color: colour, type: style.dash },
      ...endLabel("Fair", band.fair, 400),
    },
  ];
}

function styleOf(band: BandResponse, targetName: string): BandStyle {
  if (band.model === null) {
    return {
      name: targetName,
      colour: cssToken(TARGET_TOKEN),
      fill: 0.2,
      edgeWidth: 2,
      edgeOpacity: 1,
      fairWidth: 2.5,
      dash: [8, 4],
      endLabels: true,
    };
  }
  return {
    name: MODEL_NAME[band.model],
    colour: cssToken(MODEL_TOKEN[band.model]),
    fill: 0.08,
    edgeWidth: 1,
    edgeOpacity: 0.6,
    fairWidth: 2,
    dash: DASH[band.model],
    endLabels: false,
  };
}

/** The first view: three sell windows of history (at least three months), within the period. */
function initialStart(today: number, windowEnd: number, periodStart: number) {
  return Math.max(periodStart, today - Math.max(3 * (windowEnd - today), MIN_HISTORY));
}

/** Month ticks in lower case; the year on January and on the first tick ("feb 2026", "mrt"). */
function monthTick(value: number, index: number) {
  const iso = isoOf(value);
  return index === 0 || iso.slice(5, 7) === "01" ? formatMonth(iso) : formatMonthName(iso);
}

function priceSeries(
  history: HistoryPointResponse[],
  today: number,
  windowEnd: string,
  currency: string,
) {
  const last = history.at(-1);
  return [
    {
      name: "Price",
      type: "line",
      data: history.map((p) => [at(p.date), toPlainNumber(p.close)]),
      showSymbol: false,
      sampling: "lttb",
      z: 3,
      lineStyle: { width: 1.5, color: cssToken("chart-price") },
      itemStyle: { color: cssToken("chart-price") },
      // The sell window, shaded from today to its end date, which is written at its top right.
      markArea: {
        silent: true,
        itemStyle: { color: cssToken("muted"), opacity: 0.7 },
        label: {
          formatter: formatDate(windowEnd),
          position: "insideTopRight",
          color: cssToken("chart-today"),
          fontSize: 12,
        },
        data: [[{ xAxis: today }, { xAxis: at(windowEnd) }]],
      },
      // D08 "today" marker: the last price date, where the history ends and the bands start.
      markLine: {
        silent: true,
        symbol: "none",
        lineStyle: { color: cssToken("chart-today"), type: [4, 3], width: 1 },
        label: {
          formatter: "Today",
          position: "end",
          color: cssToken("chart-today"),
          fontSize: 12,
          fontWeight: 500,
        },
        data: [{ xAxis: today }],
      },
    },
    {
      name: "Last close",
      type: "line",
      silent: true,
      z: 4,
      data: last ? [[today, toPlainNumber(last.close)]] : [],
      symbol: "circle",
      symbolSize: 8,
      itemStyle: { color: cssToken("chart-price"), borderColor: cssToken("card"), borderWidth: 2 },
      label: {
        show: true,
        position: "top",
        distance: 10,
        formatter: () => (last ? formatPrice(last.close, currency) : ""),
        color: cssToken("foreground"),
        fontSize: 12,
        fontWeight: 600,
        backgroundColor: cssToken("card"),
        padding: [0, 3],
        borderRadius: 3,
      },
    },
  ];
}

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
  currency,
  className,
}: ProjectionChartProps) {
  const host = useRef<HTMLDivElement>(null);
  const chart = useEchart(host);
  const today = at(history.at(-1)?.date ?? periodStart);

  useEffect(() => {
    const series: object[] = priceSeries(history, today, windowEnd, currency);
    for (const band of bands) {
      if (band.model !== null && hidden.includes(band.model)) continue;
      series.push(...bandSeries(band, styleOf(band, targetName), currency));
    }
    const span = {
      startValue: initialStart(today, at(windowEnd), at(periodStart)),
      endValue: at(windowEnd),
    };
    chart.current?.setOption(
      {
        animation: false,
        useUTC: true,
        grid: { left: 56, right: 112, top: 24, bottom: 88 },
        tooltip: {
          trigger: "axis",
          valueFormatter: (value: number) => formatPrice(String(value), currency),
        },
        xAxis: { type: "time", axisLabel: { formatter: monthTick } },
        yAxis: { type: "value", scale: true, axisLabel: { formatter: priceAxisLabel } },
        dataZoom: [
          { type: "inside", ...span },
          { type: "slider", height: 36, bottom: 24, showDetail: false, ...span },
        ],
        series,
      },
      true,
    );
  }, [history, bands, hidden, windowEnd, periodStart, targetName, currency, today, chart]);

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
