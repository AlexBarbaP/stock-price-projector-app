import type { ECharts } from "echarts/core";
import { formatMonth, formatMonthName } from "./format";

export const DAY = 86_400_000;

/** The ISO date of a UTC timestamp, for the shared date formats. */
const isoOf = (time: number) => new Date(time).toISOString().slice(0, 10);

/**
 * The month step of the axis for a view of this length: 1, 3 or 6 as in the design (Main script
 * l.425-426), then a year and two years for the longer views of the Max period, which the design
 * does not draw.
 */
export function monthStep(view: [number, number]): number {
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

type ZoomState = { startValue?: number; endValue?: number };

/**
 * Keeps the month axis in step with the zoom: after each zoom, the axis takes the step for the
 * view now shown. Returns the unsubscribe.
 */
export function followMonthZoom(chart: ECharts, range: [number, number]) {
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
