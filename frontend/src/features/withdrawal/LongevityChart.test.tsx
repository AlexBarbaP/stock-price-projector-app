import { render } from "@testing-library/react";
import { vi } from "vitest";
import type { LifetimeSnapshotItem } from "@/api/generated";

const setOption = vi.fn();
const init = vi.fn(() => ({ setOption, resize: vi.fn(), dispose: vi.fn() }));
vi.mock("echarts/core", () => ({ init, use: vi.fn(), registerTheme: vi.fn() }));
vi.mock("echarts/charts", () => ({ LineChart: {}, BarChart: {} }));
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

const { default: LongevityChart } = await import("./LongevityChart");

const snap = (year: number, median: string, pessimistic: string) =>
  ({
    year,
    target: "24000.00",
    horizon_months: 600,
    computed_at: "2026-11-01T10:00:00Z",
    median: { years: median, months: 0, beyond_horizon: false },
    pessimistic: { years: pessimistic, months: 0, beyond_horizon: false },
  }) as LifetimeSnapshotItem;

describe("LongevityChart", () => {
  it("draws the years oldest first with the median and pessimistic years as lines", () => {
    render(<LongevityChart snapshots={[snap(2026, "30.5", "21.0"), snap(2025, "28.0", "19.5")]} />);
    const option = setOption.mock.calls[0][0];
    expect(option.xAxis.data).toEqual(["2025", "2026"]);
    expect(option.series.map((s: { name: string; data: number[] }) => [s.name, s.data])).toEqual([
      ["Median", [28, 30.5]],
      ["Pessimistic", [19.5, 21]],
    ]);
  });

  it("shows 50+ in the tooltip for a snapshot beyond the horizon", () => {
    const beyond = snap(2026, "50.0", "21.0");
    beyond.median.beyond_horizon = true;
    render(<LongevityChart snapshots={[beyond, snap(2025, "28.0", "19.5")]} />);
    const option = setOption.mock.calls[setOption.mock.calls.length - 1]?.[0];
    const row = (seriesName: string, dataIndex: number, value: number) =>
      option.tooltip.formatter([{ seriesName, dataIndex, value, axisValueLabel: "x" }]);
    expect(row("Median", 1, 50)).toContain("50+ years");
    expect(row("Median", 0, 28)).toContain("28,0 years");
    expect(row("Pessimistic", 1, 21)).toContain("21,0 years");
  });

  it("keeps a single saved year visible with a marker on each series, legend clear of the axis name", () => {
    render(<LongevityChart snapshots={[snap(2026, "6.6", "6.3")]} />);
    const option = setOption.mock.calls[setOption.mock.calls.length - 1]?.[0];
    expect(option.series).toHaveLength(2);
    for (const s of option.series) {
      expect(s.symbol).toBe("circle");
      expect(s.showSymbol).toBe(true);
    }
    expect(option.legend.left).toBe("center");
  });
});
