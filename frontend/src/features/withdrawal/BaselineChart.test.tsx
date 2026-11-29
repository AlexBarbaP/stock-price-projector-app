import { render } from "@testing-library/react";
import { vi } from "vitest";
import type { BaselineYearResponse } from "@/api/generated";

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

const { default: BaselineChart } = await import("./BaselineChart");

const year = (y: number, actual: string, baseline: string) =>
  ({
    year: y,
    first_month: 1,
    last_month: 12,
    symbols: [],
    totals: {
      compared_symbol_ids: [],
      actual_proceeds: actual,
      baseline_proceeds: baseline,
      difference: "0.00",
      difference_percent: null,
    },
  }) as BaselineYearResponse;

describe("BaselineChart", () => {
  it("draws the years oldest first with the actual and baseline totals as bars", () => {
    render(
      <BaselineChart
        years={[year(2026, "5000.00", "4800.00"), year(2025, "3940.00", "3840.00")]}
      />,
    );
    const option = setOption.mock.calls[0][0];
    expect(option.yAxis.axisLabel.formatter(3940).replaceAll("\u00a0", " ")).toBe("€ 3.940");
    expect(option.xAxis.data).toEqual(["2025", "2026"]);
    expect(option.series.map((s: { name: string; data: number[] }) => [s.name, s.data])).toEqual([
      ["Actual proceeds", [3940, 5000]],
      ["Baseline proceeds", [3840, 4800]],
    ]);
    expect(option.tooltip.valueFormatter(3940).replaceAll("\u00a0", " ")).toBe("€ 3.940,00");
  });
});
