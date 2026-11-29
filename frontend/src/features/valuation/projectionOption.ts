import type { ECharts } from "echarts/core";
import type { BandResponse, HistoryPointResponse, ModelId } from "@/api/generated";
import { formatDate, formatMonth, formatMonthName, formatPrice } from "@/lib/format";
import { priceAxisLabel } from "@/lib/echartsTheme";
import { cssToken } from "@/lib/tokens";
import { toPlainNumber } from "@/lib/plainNumber";
import { MODEL_NAME, MODEL_TOKEN, TARGET_TOKEN } from "./labels";

/** What the "Price and targets" chart draws. */
export type ProjectionInput = {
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

/**
 * The month step of the axis for a view of this length: 1, 3 or 6 as in the design (Main script
 * l.425-426), then a year and two years for the longer views of the Max period, which the design
 * does not draw.
 */
function monthStep(view: [number, number]): number {
  const months = (view[1] - view[0]) / (30.44 * DAY);
  if (months <= 15) return 1;
  if (months <= 30) return 3;
  if (months <= 60) return 6;
  return months <= 120 ? 12 : 24;
}

/** Whether a month start falls on the step: January always does, even years for two-year steps. */
function onStep(time: number, step: number): boolean {
  const date = new Date(time);
  if (step <= 12) return date.getUTCMonth() % step === 0;
  return date.getUTCMonth() === 0 && date.getUTCFullYear() % (step / 12) === 0;
}

/** Every month start in the range that falls on the step, as UTC times. */
function monthStarts(range: [number, number], step: number): number[] {
  const first = new Date(range[0]);
  const year = first.getUTCFullYear();
  let month = first.getUTCMonth() + (first.getUTCDate() === 1 ? 0 : 1);
  const ticks: number[] = [];
  for (let t = Date.UTC(year, month); t <= range[1]; t = Date.UTC(year, ++month)) {
    if (onStep(t, step)) ticks.push(t);
  }
  return ticks;
}

/**
 * The x-axis: one tick per month start on the step for the view, so ECharts never adds mid-month
 * ticks. Labels are lower-case months with the year on the first label shown, on January, and on
 * every label when the step is over a month (VA-41). ECharts keeps only the values inside the
 * view, and the label index counts from the first one shown.
 */
export function monthAxis(range: [number, number], view: [number, number]) {
  const step = monthStep(view);
  const customValues = monthStarts(range, step);
  const formatter = (value: number, index: number) => {
    const iso = isoOf(value);
    const withYear = index === 0 || step > 1 || iso.slice(5, 7) === "01";
    return withYear ? formatMonth(iso) : formatMonthName(iso);
  };
  return { type: "time", axisLabel: { customValues, formatter }, axisTick: { customValues } };
}

/** The time range the chart's data covers: the first close to the window end. */
const rangeOf = (input: ProjectionInput): [number, number] => [
  at(input.history[0]?.date ?? input.periodStart),
  at(input.windowEnd),
];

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
      // The sell window, shaded from today to its end date, which is written above its right edge.
      markArea: {
        silent: true,
        itemStyle: { color: cssToken("muted"), opacity: 0.7 },
        label: {
          formatter: formatDate(windowEnd),
          // On the row of "Today", above the plot, ending at the window end.
          position: ["100%", -5],
          align: "right",
          verticalAlign: "bottom",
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
        position: "left",
        distance: 8,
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

/** The last price date: where the history ends and the bands start. */
export const todayOf = (input: ProjectionInput) =>
  at(input.history.at(-1)?.date ?? input.periodStart);

/** The whole ECharts option of the chart; drawing only, every figure comes from the API. */
export function projectionOption(input: ProjectionInput) {
  const { history, bands, hidden, windowEnd, periodStart, targetName, currency } = input;
  const today = todayOf(input);
  const series: object[] = priceSeries(history, today, windowEnd, currency);
  for (const band of bands) {
    if (band.model !== null && hidden.includes(band.model)) continue;
    series.push(...bandSeries(band, styleOf(band, targetName), currency));
  }
  const span = {
    startValue: initialStart(today, at(windowEnd), at(periodStart)),
    endValue: at(windowEnd),
  };
  return {
    animation: false,
    useUTC: true,
    grid: { left: 56, right: 112, top: 24, bottom: 88 },
    tooltip: {
      trigger: "axis",
      valueFormatter: (value: number) => formatPrice(String(value), currency),
    },
    xAxis: monthAxis(rangeOf(input), [span.startValue, span.endValue]),
    yAxis: { type: "value", scale: true, axisLabel: { formatter: priceAxisLabel } },
    dataZoom: [
      { type: "inside", ...span },
      { type: "slider", height: 36, bottom: 24, showDetail: false, ...span },
    ],
    series,
  };
}

type ZoomState = { startValue?: number; endValue?: number };

/**
 * Keeps the month axis in step with the zoom: after each zoom, the axis takes the step for the
 * view now shown. Returns the unsubscribe.
 */
export function followZoom(chart: ECharts, input: ProjectionInput) {
  const range = rangeOf(input);
  let step: number | null = null;
  const onZoom = () => {
    const zoom = (chart.getOption().dataZoom as ZoomState[] | undefined)?.[0];
    if (zoom?.startValue === undefined || zoom.endValue === undefined) return;
    const view: [number, number] = [zoom.startValue, zoom.endValue];
    // The labels only change with the step; the first-shown year follows the view by itself.
    if (monthStep(view) === step) return;
    step = monthStep(view);
    chart.setOption({ xAxis: monthAxis(range, view) });
  };
  chart.on("datazoom", onZoom);
  return () => {
    chart.off("datazoom", onZoom);
  };
}
