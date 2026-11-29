import { render } from "@testing-library/react";
import { vi } from "vitest";
import type { LongevityResponse } from "@/api/generated";

const setOption = vi.fn();
const init = vi.fn(() => ({ setOption, resize: vi.fn(), dispose: vi.fn() }));
vi.mock("echarts/core", () => ({ init, use: vi.fn(), registerTheme: vi.fn() }));
vi.mock("echarts/charts", () => ({ LineChart: {}, BarChart: {}, CustomChart: {} }));
vi.mock("echarts/components", () => ({
  DataZoomComponent: {},
  GridComponent: {},
  LegendComponent: {},
  MarkAreaComponent: {},
  MarkLineComponent: {},
  MarkPointComponent: {},
  TooltipComponent: {},
}));
vi.mock("echarts/renderers", () => ({ SVGRenderer: {} }));
// jsdom has no stylesheet: a token reads as its own name.
vi.mock("@/lib/tokens", () => ({ cssToken: (name: string) => `token:${name}` }));

const { default: LongevityChart } = await import("./LongevityChart");

const point = (year: number, p10: string, p50: string, p90: string) => ({ year, p10, p50, p90 });

const data = (over: Partial<LongevityResponse> = {}) =>
  ({
    status: "ok",
    percentiles: [
      point(2026, "200000.00", "200000.00", "200000.00"),
      point(2027, "190000.00", "195000.00", "230000.00"),
      point(2028, "170000.00", "185000.00", "260000.00"),
    ],
    median: { years: "19.3", months: 232, beyond_horizon: false, until_year: 2045 },
    pessimistic: { years: "13.1", months: 157, beyond_horizon: false, until_year: 2039 },
    horizon_months: 600,
    ...over,
  }) as LongevityResponse;

const lastOption = () => setOption.mock.calls[setOption.mock.calls.length - 1][0];
type Series = {
  name: string;
  type: string;
  data: unknown[];
  lineStyle?: { type?: string; width?: number; opacity?: number };
  markLine?: { data: { xAxis: number }[]; label: { formatter: string } };
  markPoint?: {
    data: { coord: [number, number]; label: { formatter: string }; itemStyle: { color: string } }[];
  };
  renderItem?: (
    params: unknown,
    api: { coord: (point: [number, number]) => [number, number] },
  ) => { type: string; shape: { points: [number, number][] } };
};
const seriesNamed = (name: string) =>
  (lastOption().series as Series[]).find((s) => s.name === name)!;
const shown = { median: true, band: true };

describe("LongevityChart", () => {
  it("draws the median and the 10th percentile as lines from the API's percentiles", () => {
    render(<LongevityChart data={data()} shown={shown} />);

    expect(seriesNamed("Median").data).toEqual([
      [2026, 200000],
      [2027, 195000],
      [2028, 185000],
    ]);
    const p10 = seriesNamed("10th percentile");
    expect(p10.data).toEqual([
      [2026, 200000],
      [2027, 190000],
      [2028, 170000],
    ]);
    expect(p10.lineStyle).toMatchObject({ type: "dashed", width: 1.5 });
    expect(seriesNamed("Median").lineStyle).toMatchObject({ width: 2 });
  });

  it("fills the band between the 10th and the 90th percentile with one polygon", () => {
    render(<LongevityChart data={data()} shown={shown} />);

    const band = seriesNamed("10th–90th percentile");
    const polygon = band.renderItem!({}, { coord: (p) => p });
    expect(polygon.type).toBe("polygon");
    expect(polygon.shape.points).toEqual([
      [2026, 200000],
      [2027, 230000],
      [2028, 260000],
      [2028, 170000],
      [2027, 190000],
      [2026, 200000],
    ]);
  });

  it("marks today at the first year and labels the axis as counted from this month", () => {
    render(<LongevityChart data={data()} shown={shown} />);
    const option = lastOption();

    const marked = (option.series as Series[]).find((s) => s.markLine)!;
    expect(marked.markLine!.data).toEqual([{ xAxis: 2026 }]);
    expect(marked.markLine!.label.formatter).toBe("Today");
    expect(option.xAxis.name).toBe("Years counted from this month");
    expect(option.xAxis.axisLabel.formatter(2036)).toBe("2036");
  });

  it("writes the value axis in compact euros", () => {
    render(<LongevityChart data={data()} shown={shown} />);

    const label = lastOption().yAxis.axisLabel.formatter;
    expect(label(200000).replaceAll(" ", " ")).toBe("€ 200k");
    expect(label(0).replaceAll(" ", " ")).toBe("€ 0");
  });

  it("marks where each projection runs out: filled for the median, hollow for the 10th percentile", () => {
    render(<LongevityChart data={data()} shown={shown} />);

    const [median] = seriesNamed("Median").markPoint!.data;
    expect(median.coord).toEqual([2045, 0]);
    expect(median.label.formatter).toBe("19 y");
    const [pessimistic] = seriesNamed("10th percentile").markPoint!.data;
    expect(pessimistic.coord).toEqual([2039, 0]);
    expect(pessimistic.label.formatter).toBe("13 y");
    expect(median.itemStyle.color).toBe("token:foreground");
    expect(pessimistic.itemStyle.color).toBe("token:card");
  });

  it("draws no end marker for a projection that outlasts the horizon", () => {
    render(
      <LongevityChart
        data={data({
          median: { years: "50.0", months: 600, beyond_horizon: true, until_year: 2076 },
        })}
        shown={shown}
      />,
    );

    expect(seriesNamed("Median").markPoint).toBeUndefined();
  });

  it("leaves out the median or the band when its chip is off", () => {
    render(<LongevityChart data={data()} shown={{ median: false, band: true }} />);
    expect((lastOption().series as Series[]).map((s) => s.name)).not.toContain("Median");
    expect((lastOption().series as Series[]).map((s) => s.name)).toContain("10th–90th percentile");

    render(<LongevityChart data={data()} shown={{ median: true, band: false }} />);
    const names = (lastOption().series as Series[]).map((s) => s.name);
    expect(names).toContain("Median");
    expect(names).not.toContain("10th–90th percentile");
    expect(names).not.toContain("10th percentile");
  });
});
