import { init, type ECharts } from "echarts/core";
import { ETF_THEME, registerEtfTheme } from "@/lib/echartsTheme";
import { followZoom, projectionOption, type ProjectionInput } from "./projectionOption";

/** Months as the axis names them in Dutch, lower case. */
const MONTH = /^(jan|feb|mrt|apr|mei|jun|jul|aug|sep|okt|nov|dec)( \d{4})?$/;

const input = (windowEnd: string, periodStart: string): ProjectionInput => ({
  history: [
    { date: periodStart, close: "80.0000" },
    { date: "2026-11-21", close: "98.3100" },
  ],
  bands: [
    {
      model: null,
      start_date: "2026-11-21",
      end_date: windowEnd,
      start_price: "98.3100",
      low: "90.0800",
      fair: "97.7500",
      high: "104.8000",
    },
  ],
  hidden: [],
  windowEnd,
  periodStart,
  targetName: "Consensus of 4 models",
  modelNames: {
    trend_channel: "Log-linear trend channel",
    monte_carlo: "Monte Carlo (GBM)",
    record_high: "Record high / drawdown",
    technical: "Technical indicators",
  },
  currency: "EUR",
});

const charts: ECharts[] = [];
afterEach(() => charts.splice(0).forEach((c) => c.dispose()));

/** A real ECharts chart, at the design's size, drawing the projection option. */
function draw(data: ProjectionInput) {
  registerEtfTheme();
  const chart = init(null, ETF_THEME, { renderer: "svg", ssr: true, width: 1096, height: 504 });
  charts.push(chart);
  chart.setOption(projectionOption(data));
  return chart;
}

/** The x-axis labels ECharts drew, left to right. */
function monthLabels(chart: ECharts): string[] {
  const svg = chart.renderToSVGString();
  const texts = [
    ...svg.matchAll(/<text[^>]*transform="translate\(([\d.]+) [^)]*\)"[^>]*>([^<]*)</g),
  ]
    .map((m) => ({ x: Number(m[1]), text: m[2] ?? "" }))
    .filter((t) => MONTH.test(t.text));
  return texts.sort((a, b) => a.x - b.x).map((t) => t.text);
}

describe("the projection chart's month axis, as ECharts draws it", () => {
  it("names each month once, with the year on the first label and in January", () => {
    // 3-month window to 22 feb 2027: the view opens on 15 feb 2026, about a year.
    const labels = monthLabels(draw(input("2027-02-22", "2023-11-22")));
    expect(labels).toEqual([
      "mrt 2026",
      "apr",
      "mei",
      "jun",
      "jul",
      "aug",
      "sep",
      "okt",
      "nov",
      "dec",
      "jan 2027",
      "feb",
    ]);
  });

  it("puts no tick between months on a short view", () => {
    // 1-month window over a 6M period: the view opens on 22 aug 2026.
    const labels = monthLabels(draw(input("2026-12-22", "2026-05-22")));
    expect(labels).toEqual(["sep 2026", "okt", "nov", "dec"]);
  });

  it("steps six months, each with its year, on a long view", () => {
    // 1-year window: the view opens on the 3Y period start.
    const labels = monthLabels(draw(input("2027-11-21", "2023-11-22")));
    expect(labels).toEqual([
      "jan 2024",
      "jul 2024",
      "jan 2025",
      "jul 2025",
      "jan 2026",
      "jul 2026",
      "jan 2027",
      "jul 2027",
    ]);
  });

  it("steps whole years on views longer than the design's, so no label is dropped for overlap", () => {
    // 5-year window over a Max period from 2 jan 2012: the view spans almost twenty years.
    const labels = monthLabels(draw(input("2031-11-27", "2012-01-02")));
    expect(labels).toEqual([
      "jan 2014",
      "jan 2016",
      "jan 2018",
      "jan 2020",
      "jan 2022",
      "jan 2024",
      "jan 2026",
      "jan 2028",
      "jan 2030",
    ]);
  });

  it("steps three months, each with its year, on a view of about two years", () => {
    const data = input("2027-11-21", "2023-11-22");
    const chart = draw(data);
    followZoom(chart, data);
    chart.dispatchAction({
      type: "dataZoom",
      startValue: Date.parse("2025-12-10"),
      endValue: Date.parse("2027-11-21"),
    });
    expect(monthLabels(chart)).toEqual([
      "jan 2026",
      "apr 2026",
      "jul 2026",
      "okt 2026",
      "jan 2027",
      "apr 2027",
      "jul 2027",
      "okt 2027",
    ]);
  });

  it("follows the zoom: a few months zoomed in name each month, the first with its year", () => {
    const data = input("2027-11-21", "2023-11-22");
    const chart = draw(data);
    followZoom(chart, data);
    chart.dispatchAction({
      type: "dataZoom",
      startValue: Date.parse("2026-05-20"),
      endValue: Date.parse("2026-09-10"),
    });
    expect(monthLabels(chart)).toEqual(["jun 2026", "jul", "aug", "sep"]);
  });
});
